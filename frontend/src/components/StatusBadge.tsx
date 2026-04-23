import type { DocumentStatus } from "../types";

type StatusBadgeProps = {
  status: DocumentStatus;
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const labels: Record<DocumentStatus, string> = {
    uploaded: "загружен",
    processing: "обработка",
    indexed: "готово",
    failed: "ошибка",
  };

  return <span className={`status-badge status-badge--${status}`}>{labels[status]}</span>;
}
