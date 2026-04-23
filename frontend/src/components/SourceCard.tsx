import type { SourceItem } from "../types";

type SourceCardProps = {
  source: SourceItem;
};

export function SourceCard({ source }: SourceCardProps) {
  return (
    <article className="source-card">
      <div className="source-card__meta">
        <span>{source.filename}</span>
        <span>релевантность {source.score.toFixed(3)}</span>
      </div>
      <div className="source-card__meta">
        <span>{source.section || "Без названия"}</span>
        <span>{source.page ? `стр. ${source.page}` : "фрагмент"}</span>
      </div>
      <p>{source.chunk_text}</p>
    </article>
  );
}
