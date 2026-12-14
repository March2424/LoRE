from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest

from fastapi.testclient import TestClient

from run_api import create_app


class TranslationDeletionTests(unittest.TestCase):
    def test_delete_selected_and_all_preserves_source_graph_and_locks(self):
        with TemporaryDirectory() as directory, TestClient(create_app(Path(directory), offline=True, projects_only=True)) as client:
            def post(path, key, **kwargs):
                response = client.post(path, headers={"Idempotency-Key": key}, **kwargs)
                self.assertTrue(response.is_success, response.text)
                return response.json()

            def wait_job(job_id, status):
                deadline = monotonic() + 10
                while monotonic() < deadline:
                    job = client.get(f"/jobs/{job_id}").json()
                    if job["status"] not in {"queued", "running"}:
                        self.assertEqual(job["status"], status, job)
                        return job
                    sleep(.1)
                self.fail(f"Job {job_id} did not finish")

            project = post("/projects", "project", json={"name": "Deletion", "source_lang": "en", "target_lang": "zh"})
            base = f"/projects/{project['project_id']}"
            remove = base + "/translations/delete"
            imported = post(base + "/imports?filename=menu.csv", "import", content=b"id,source_text,text_type,context\na,Start,ui,menu\nb,Save,ui,menu\nc,Exit,ui,menu\n")
            ids = {r["key"]: r["occurrence_id"] for r in client.get(base + "/resources").json()["resources"]}
            term = post(base + "/memory/drafts", "term", json={"kind": "term", "occurrence_id": ids["b"],
                "source_version": 1, "quote": "Save", "source": "Save", "target": "保存", "mandatory": True})
            post(base + f"/memory/{term['record_id']}/{term['version']}/approve", "approve-term", json={"reason": "terminology"})
            build = post(base + "/graph/build", "build", json={"extract": False})
            wait_job(build["job_id"], "completed")
            graph = client.get(base + "/graph").json()
            app = client.app.state.workbench
            for key, target, verdict in (("a", "开始", "pass"), ("b", "保存", "pass"), ("c", "退出", "needs_human")):
                app.fixture[ids[key]] = {"selector": '{"selected_ids":[],"rationale":"fixture"}',
                                         "translator": target, "reviewer": [{"verdict": verdict, "reason": "fixture"}]}
            def translate(keys, label, status, intents=("translate",)):
                started = post("/jobs", label, json={"selection": {"project": project["project_id"]},
                               "targets": [ids[k] for k in keys], "intents": list(intents)})
                return wait_job(started["job_id"], status)

            completed = translate("ab", "translate", "completed", ("translate", "export"))
            draft_job = translate("c", "draft-job", "awaiting_review")
            draft, = draft_job["items"]
            version_route = f"/jobs/{completed['job_id']}/versions/{ids['b']}"
            post(version_route + "/lock", "lock", json={"expected_version": 1})
            all_spec = {"scope": "all"}
            all_before = post(remove + "?preview=true", "preview-all", json=all_spec)
            self.assertEqual((all_before["count"], all_before["skipped_locked"]), (2, 1))
            selected = {"scope": "selected", "occurrence_ids": [ids["a"], ids["c"]]}
            preview = post(remove + "?preview=true", "preview-selected", json=selected)
            confirm = {**selected, "expected_token": preview["token"]}
            receipt = post(remove, "delete-selected", json=confirm)
            self.assertEqual(set(receipt["deleted"]), {ids["a"], ids["c"]})
            self.assertEqual(post(remove, "delete-selected", json=confirm), receipt)
            stale = client.post(remove, headers={"Idempotency-Key": "stale"}, json={**all_spec, "expected_token": all_before["token"]})
            self.assertEqual((stale.status_code, stale.json()["reason"]), (409, "translation_deletion_changed"))
            draft_approval = client.post(f"/jobs/{draft_job['job_id']}/items/0/{ids['c']}/approve", headers={"Idempotency-Key": "stale-approval"},
                json={"target": "退出", "expected_version": draft["expected_version"], "expected_draft_hash": draft["draft_hash"]})
            self.assertEqual(draft_approval.status_code, 409)
            cached_export = client.get(f"/jobs/{completed['job_id']}/files/export.json").json()
            self.assertEqual([r["occurrence_id"] for r in cached_export["records"]], [ids["b"]])
            delivery = base + f"/imports/{imported['import_id']}/export/report"
            self.assertEqual(client.get(delivery).json()["translated"], 1)

            post(version_route + "/unlock", "unlock", json={"expected_version": 1})
            preview = post(remove + "?preview=true", "preview-all-again", json=all_spec)
            self.assertEqual(post(remove, "delete-all", json={**all_spec, "expected_token": preview["token"]})["deleted"], [ids["b"]])
            self.assertEqual(client.get(base + "/graph").json(), graph)
            self.assertEqual(client.get(delivery).json()["translated"], 0)
            self.assertEqual(client.get(base + "/resources").json()["counts"]["untranslated"], 3)
            self.assertEqual([r["kind"] for r in client.get(base + "/memory").json()["approved"]], ["term"])
            retranslated = translate("a", "translate-again", "completed")
            self.assertGreater(retranslated["items"][0]["version"], 1)
