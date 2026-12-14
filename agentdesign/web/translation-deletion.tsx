import { useEffect, useState } from "react";
import { json, post, type Project } from "./api";
import { useI18n } from "./i18n";
import { Button, ErrorNote, Modal, useAction } from "./ui";

export type DeletedTranslations = { deleted: string[]; skipped_locked: number };
type Preview = { count: number; skipped_locked: number; token: string };

export function TranslationDeletion({ project, ids, close, deleted }: {
  project: Project; ids?: string[]; close: () => void; deleted: (result: DeletedTranslations) => void;
}) {
  const { t } = useI18n();
  const [preview, setPreview] = useState<Preview>();
  const action = useAction();
  const path = `/projects/${project.project_id}/translations/delete`;
  const scope = ids ? { scope: "selected", occurrence_ids: ids } : { scope: "all" };
  const load = () => void action.run(async () => {
    setPreview(undefined);
    setPreview(await json<Preview>(`${path}?preview=true`, post(scope)));
  });
  useEffect(load, []);
  return <Modal title={ids ? t("Delete Selected Translations", "删除勾选译文") : t("Delete All Project Translations", "删除项目全部译文")} close={close}>
    <p>{project.name}{ids && t(` · ${ids.length} selected`, ` · 已勾选 ${ids.length} 条`)}</p>
    <p>{t("Removes translation versions and drafts, and retires related translation memory. Source files, the graph and independent glossary entries and notes stay in the project. Deleted translations cannot be restored from version history.",
      "删除译文版本和草稿，并使相关翻译记忆失效。原文文件、图谱、独立维护的术语和笔记会保留。删除后无法通过版本历史恢复。")}</p>
    <ErrorNote error={action.error} />
    {preview ? <div className="note note--bad" role="status">
      {preview.count ? t(`${preview.count} entries with translations or drafts will be cleared.`, `将清除 ${preview.count} 条的译文或草稿。`)
        : t("There are no translations to delete in this selection.", "选定范围内没有可删除的译文。")}
      {preview.skipped_locked > 0 && <p>{t(`${preview.skipped_locked} locked entries will be kept.`, `将保留 ${preview.skipped_locked} 条人工锁定的译文。`)}</p>}
    </div> : action.busy && <p role="status">{t("Checking translations…", "正在检查待删除的译文…")}</p>}
    <div className="dialog__foot">
      <Button ghost disabled={action.busy} onClick={close}>{t("Cancel", "取消")}</Button>
      {!!action.error && <Button disabled={action.busy} onClick={load}>{t("Refresh Preview", "重新检查范围")}</Button>}
      <Button className="btn--danger" disabled={action.busy || !preview?.count || !!action.error} onClick={() => void action.run(async () => {
        const result = await json<DeletedTranslations>(path, post({ ...scope, expected_token: preview?.token }));
        deleted(result);
      })}>{t("Confirm Delete", "确认删除")}</Button>
    </div>
  </Modal>;
}

export function TranslationDeletionNotice({ result }: { result?: DeletedTranslations }) {
  const { t } = useI18n();
  if (!result) return null;
  return <div className="note note--ok" role="status">
    {t(`Cleared translations for ${result.deleted.length} entries.`, `已清除 ${result.deleted.length} 条的译文。`)}
    {result.skipped_locked > 0 && t(` Kept ${result.skipped_locked} locked entries.`, `保留了 ${result.skipped_locked} 条人工锁定的译文。`)}
  </div>;
}
