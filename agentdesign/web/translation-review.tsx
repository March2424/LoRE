import { useEffect, useState } from "react";
import { type InspectData, type Item, type Job, json, post } from "./api";
import { useI18n } from "./i18n";
import { Button, Empty, ErrorNote, Modal } from "./ui";

type ReviewRow = {
  id: string;
  item?: Item;
  text: string;
  selected: boolean;
  approved: boolean;
  error?: unknown;
};

export function TranslationReview({ scope, ids, job, changed, close }: {
  scope: string; ids: string[]; job?: Job; changed: () => void; close: () => void;
}) {
  const { t } = useI18n();
  const [rows, setRows] = useState<ReviewRow[]>();
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    void Promise.all(ids.map(async id => {
      try {
        const item = job ? [...job.items].reverse().find(row => row.occurrence_id === id)
          : (await json<InspectData>(`/occurrences/${scope}/${encodeURIComponent(id)}/inspect`)).active_item;
        return { id, item: item ?? undefined, text: item?.target ?? "",
          selected: !!item?.next_actions.includes("review_item"), approved: false };
      } catch (error) {
        return { id, text: "", selected: false, approved: false, error };
      }
    })).then(result => { if (active) setRows(result); });
    return () => { active = false; };
  }, [scope, ids, job]);

  const update = (id: string, patch: Partial<ReviewRow>) => setRows(current =>
    current?.map(row => row.id === id ? { ...row, ...patch } : row));
  const approve = async (targets: ReviewRow[]) => {
    setBusy(true);
    try {
      for (const row of targets) {
        if (!row.item || row.approved || !row.text.trim()) continue;
        try {
          await json(row.item.evidence_url.replace(/\/evidence$/, "/approve"), post({
            target: row.text, expected_version: row.item.expected_version,
            expected_draft_hash: row.item.draft_hash,
          }));
          update(row.id, { approved: true, selected: false, error: undefined });
        } catch (error) {
          update(row.id, { error });
        }
      }
    } finally {
      setBusy(false);
      changed();
    }
  };
  const selected = rows?.filter(row => row.selected && !row.approved && row.text.trim()) ?? [];
  return <Modal title={t("Review Translations", "人工审核译文")} close={() => { if (!busy) close(); }}>
    <p>{t("Check and edit the translations, then approve individually or in bulk. Human approval is final. Format and terminology checks are advisory.",
      "核对或修改译文后，可逐条或批量批准。人工批准以你确认的译文为准，格式和术语检查仅作提示。")}</p>
    {!rows && <Empty title={t("Loading drafts…", "正在读取待审译文…")} />}
    <div className="stack">
      {rows?.map(row => {
        const editable = !!row.item?.next_actions.includes("review_item") && !row.approved;
        return <div className="block stack" key={row.id}>
          <div className="row-set">
            <input type="checkbox" aria-label={t("Select for approval", "选择批准此条")}
              checked={row.selected} disabled={busy || !editable}
              onChange={event => update(row.id, { selected: event.target.checked })} />
            <span>{row.approved ? t("Approved", "已批准") : editable ? t("Awaiting Review", "待人工审核")
              : t("This entry is currently unavailable for approval", "此条目当前无法批准，请查看任务状态")}</span>
          </div>
          <div className="source text-block">{row.item?.source ?? row.id}</div>
          <textarea className="target" aria-label={t("Translation", "译文")} maxLength={5000}
            value={row.text} readOnly={!editable || busy}
            onChange={event => update(row.id, { text: event.target.value })} />
          {!row.text && editable && <p className="hint">{t("No draft was generated. Enter a translation to approve it.", "此条尚未生成草稿，可填入译文后批准。")}</p>}
          <ErrorNote error={row.error} />
          {editable && <Button small disabled={busy || !row.text.trim()} onClick={() => void approve([row])}>
            {t("Approve This Translation", "批准此条译文")}
          </Button>}
        </div>;
      })}
    </div>
    <div className="dialog__foot">
      <Button ghost disabled={busy} onClick={close}>{t("Close", "关闭")}</Button>
      <Button primary disabled={busy || !selected.length} onClick={() => void approve(selected)}>
        {busy ? t("Approving…", "正在批准…") : t(`Approve Selected (${selected.length})`, `批准勾选的 ${selected.length} 条`)}
      </Button>
    </div>
  </Modal>;
}
