import { FormEvent, useEffect, useMemo, useState } from "react";
import { createCollection, deleteCollection, getIngestionJobs, uploadDocumentsWithJobs } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import type { Collection, DocumentItem, IngestionJob } from "../types";

type KnowledgeBasePageProps = {
  collections: Collection[];
  documents: DocumentItem[];
  activeCollectionId: number | null;
  onCollectionCreated: () => Promise<void>;
  onUploadFinished: () => Promise<void>;
};

export function KnowledgeBasePage({
  collections,
  documents,
  activeCollectionId,
  onCollectionCreated,
  onUploadFinished,
}: KnowledgeBasePageProps) {
  const [collectionName, setCollectionName] = useState("");
  const [description, setDescription] = useState("");
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadState, setUploadState] = useState<{
    active: boolean;
    processedCount: number;
    indexedCount: number;
    failedCount: number;
    filenames: string[];
    jobIds: number[];
  } | null>(null);
  const [deletingCollectionId, setDeletingCollectionId] = useState<number | null>(null);
  const [jobs, setJobs] = useState<IngestionJob[]>([]);

  const visibleDocuments = useMemo(() => {
    if (!activeCollectionId) {
      return documents;
    }
    return documents.filter((document) => document.collection_id === activeCollectionId);
  }, [documents, activeCollectionId]);

  const documentStats = useMemo(() => {
    const total = visibleDocuments.length;
    const indexed = visibleDocuments.filter((item) => item.status === "indexed").length;
    const processing = visibleDocuments.filter((item) => item.status === "processing").length;
    const failed = visibleDocuments.filter((item) => item.status === "failed").length;
    return { total, indexed, processing, failed };
  }, [visibleDocuments]);

  async function handleCreateCollection(event: FormEvent) {
    event.preventDefault();
    if (!collectionName.trim()) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await createCollection({ name: collectionName.trim(), description: description.trim() });
      setCollectionName("");
      setDescription("");
      await onCollectionCreated();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Не удалось создать коллекцию");
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(event: FormEvent) {
    event.preventDefault();
    if (!activeCollectionId || selectedFiles.length === 0) {
      return;
    }
    setBusy(true);
    setError(null);
    setUploadState({
      active: true,
      processedCount: 0,
      indexedCount: 0,
      failedCount: 0,
      filenames: selectedFiles.map((file) => file.name),
      jobIds: [],
    });
    try {
      const response = await uploadDocumentsWithJobs(activeCollectionId, selectedFiles);
      const uploadedDocuments = response.documents;
      setJobs(response.jobs);
      setUploadState({
        active: true,
        processedCount: uploadedDocuments.length,
        indexedCount: 0,
        failedCount: 0,
        filenames: uploadedDocuments.map((item) => item.original_name),
        jobIds: response.jobs.map((job) => job.id),
      });
      setSelectedFiles([]);
    } catch (requestError) {
      setUploadState((current) =>
        current
          ? {
              ...current,
              active: false,
            }
          : null,
      );
      setError(requestError instanceof Error ? requestError.message : "Не удалось загрузить документы");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (!uploadState?.active || !activeCollectionId) {
      return;
    }

    const intervalId = window.setInterval(() => {
      void (async () => {
      try {
        const nextJobs = await getIngestionJobs(activeCollectionId);
        const relatedJobs = nextJobs.filter((job) => uploadState.jobIds.includes(job.id));
        setJobs(relatedJobs);
        const activeJobs = relatedJobs.filter((job) => job.status === "pending" || job.status === "running");
        const indexedCount = relatedJobs.filter((job) => job.status === "completed").length;
        const failedCount = relatedJobs.filter((job) => job.status === "failed").length;
        setUploadState((current) =>
          current
            ? {
                ...current,
                indexedCount,
                failedCount,
                active: activeJobs.length > 0,
              }
            : current,
        );

        if (activeJobs.length === 0) {
          window.clearInterval(intervalId);
          await onUploadFinished();
        }
      } catch {
        // Ошибка поллинга не должна ломать экран.
      }
      })();
    }, 2000);

    return () => window.clearInterval(intervalId);
  }, [activeCollectionId, onUploadFinished, uploadState?.active, uploadState?.jobIds]);

  async function handleDeleteCollection(collection: Collection) {
    const isConfirmed = window.confirm(
      `Удалить коллекцию «${collection.name}»? Вместе с ней будут удалены связанные документы и векторные данные.`,
    );
    if (!isConfirmed) {
      return;
    }

    setDeletingCollectionId(collection.id);
    setError(null);
    try {
      await deleteCollection(collection.id);
      await onCollectionCreated();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Не удалось удалить коллекцию");
    } finally {
      setDeletingCollectionId(null);
    }
  }

  return (
    <div className="page stack">
      {uploadState?.active ? (
        <div className="loading-overlay">
          <div className="loading-card">
            <div className="loading-spinner" />
            <h3>Идёт загрузка и индексация документов</h3>
            <p>
              Файлы уже сохранены на сервере. Сейчас PortMind извлекает текст, собирает структурные чанки,
              считает эмбеддинги и пишет результат в Qdrant. При больших документах это может занять время.
            </p>
            <div className="file-list">
              {uploadState.filenames.map((filename) => (
                <span key={filename}>{filename}</span>
              ))}
            </div>
            <div className="table">
              {jobs.map((job) => (
                <div key={job.id} className="table__row">
                  <span>Задача #{job.id}</span>
                  <span>{job.stage}</span>
                  <span>{Math.round(job.progress * 100)}%</span>
                  <span>{job.message ?? "Без сообщения"}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}

      <section className="workspace-grid">
        <div className="card">
          <div className="card__header">
            <div>
              <p className="eyebrow">Создание коллекции</p>
              <h2>Добавьте новую область знаний</h2>
            </div>
          </div>
          <form className="stack" onSubmit={handleCreateCollection}>
            <input
              className="input"
              value={collectionName}
              onChange={(event) => setCollectionName(event.target.value)}
              placeholder="Например: Портовые тарифы и регламенты"
            />
            <textarea
              className="input input--textarea"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Краткое описание коллекции документов"
            />
            <button className="primary-button" type="submit" disabled={busy}>
              {busy ? "Сохранение..." : "Создать коллекцию"}
            </button>
          </form>
        </div>

        <div className="card">
          <div className="card__header">
            <div>
              <p className="eyebrow">Загрузка документов</p>
              <h2>Добавьте файлы в выбранную коллекцию</h2>
            </div>
          </div>

          <form className="stack" onSubmit={handleUpload}>
            <label className="upload-dropzone">
              <input
                type="file"
                multiple
                accept=".pdf,.docx,.txt"
                onChange={(event) => setSelectedFiles(Array.from(event.target.files ?? []))}
              />
              <strong>Выберите или перетащите файлы PDF, DOCX, TXT</strong>
              <span>
                {activeCollectionId
                  ? `Файлы будут проиндексированы в коллекцию #${activeCollectionId}`
                  : "Сначала выберите коллекцию в левой панели"}
              </span>
            </label>
            <div className="file-list">
              {selectedFiles.length === 0 ? (
                <span className="muted-text">Файлы пока не выбраны.</span>
              ) : (
                selectedFiles.map((file) => <span key={file.name}>{file.name}</span>)
              )}
            </div>
            <button className="secondary-button" type="submit" disabled={busy || !activeCollectionId || !selectedFiles.length}>
              {busy ? "Обработка..." : "Загрузить и проиндексировать"}
            </button>
          </form>
        </div>
      </section>

      {error ? <div className="error-banner">{error}</div> : null}

      {uploadState && !uploadState.active ? (
        <div className="result-block">
          <div className="result-block__header">
            <h4>Результат последней индексации</h4>
            <span>
              обработано: {uploadState.processedCount}, успешно: {uploadState.indexedCount}, ошибок: {uploadState.failedCount}
            </span>
          </div>
          <p className="answer-text">
            Документы сохранены в систему. Если у файла статус «готово», его чанки уже находятся в векторной базе и
            участвуют в поиске и ответах ассистента.
          </p>
        </div>
      ) : null}

      <section className="card">
        <div className="card__header">
          <div>
            <p className="eyebrow">Управление коллекциями</p>
            <h2>Существующие коллекции</h2>
          </div>
        </div>

        {collections.length === 0 ? (
          <div className="empty-tile">Коллекции ещё не созданы.</div>
        ) : (
          <div className="collection-list">
            {collections.map((collection) => (
              <div key={collection.id} className="collection-row">
                <div className="collection-row__info">
                  <strong>{collection.name}</strong>
                  <p>{collection.description || "Без описания"}</p>
                </div>
                <div className="collection-row__actions">
                  <span className="muted-text">{collection.document_count} док.</span>
                  <button
                    type="button"
                    className="danger-button"
                    onClick={() => handleDeleteCollection(collection)}
                    disabled={deletingCollectionId === collection.id}
                  >
                    {deletingCollectionId === collection.id ? "Удаление..." : "Удалить"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="card">
        <div className="card__header">
          <div>
            <p className="eyebrow">Состояние индексации</p>
            <h2>Список документов</h2>
          </div>
          <div className="stats-inline">
            <span>всего: {documentStats.total}</span>
            <span>готово: {documentStats.indexed}</span>
            <span>обработка: {documentStats.processing}</span>
            <span>ошибки: {documentStats.failed}</span>
          </div>
        </div>

        <div className="table">
          <div className="table__row table__row--head">
            <span>Документ</span>
            <span>Статус</span>
            <span>Чанки</span>
            <span>Коллекция</span>
          </div>
          {visibleDocuments.length === 0 ? (
            <div className="empty-tile">Документы ещё не загружены.</div>
          ) : (
            visibleDocuments.map((document) => {
              const collection = collections.find((item) => item.id === document.collection_id);
              return (
                <div key={document.id} className="table__row">
                  <div>
                    <strong>{document.original_name}</strong>
                    <p className="muted-text">{document.mime_type}</p>
                    {document.error_message ? <p className="error-text">{document.error_message}</p> : null}
                  </div>
                  <StatusBadge status={document.status} />
                  <span>{document.chunks_count}</span>
                  <span>{collection?.name ?? `#${document.collection_id}`}</span>
                </div>
              );
            })
          )}
        </div>
      </section>
    </div>
  );
}
