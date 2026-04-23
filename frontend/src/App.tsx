import { useEffect, useState } from "react";
import { Route, Routes } from "react-router-dom";
import { getCollections, getDocuments, getHealth } from "./api";
import { Sidebar } from "./components/Sidebar";
import { AboutPage } from "./pages/AboutPage";
import { KnowledgeBasePage } from "./pages/KnowledgeBasePage";
import { ServicesPage } from "./pages/ServicesPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import type { Collection, DocumentItem, HealthResponse } from "./types";

export default function App() {
  const [collections, setCollections] = useState<Collection[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [activeCollectionId, setActiveCollectionId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [healthPayload, collectionsPayload, documentsPayload] = await Promise.all([
        getHealth(),
        getCollections(),
        getDocuments(),
      ]);
      setHealth(healthPayload);
      setCollections(collectionsPayload);
      setDocuments(documentsPayload);
      setActiveCollectionId((current) => {
        if (current && collectionsPayload.some((collection) => collection.id === current)) {
          return current;
        }
        return collectionsPayload[0]?.id ?? null;
      });
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Не удалось загрузить данные");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, []);

  const activeCollection = collections.find((collection) => collection.id === activeCollectionId) ?? null;

  return (
    <div className="app-shell">
      <Sidebar
        collections={collections}
        activeCollectionId={activeCollectionId}
        onSelectCollection={setActiveCollectionId}
      />

      <main className="content">
        <header className="topbar">
          <div className="topbar__title">
            <p className="eyebrow">Состояние системы</p>
            <strong>{health?.status === "ok" ? "Готова к работе" : health?.status === "degraded" ? "Есть недоступные сервисы" : "Загрузка"}</strong>
          </div>
          <div className="service-strip">
            {health
              ? Object.entries(health.services).map(([service, state]) => (
                  <span key={service} className={`service-pill ${state.ok ? "service-pill--ok" : "service-pill--warn"}`}>
                    {service}: {state.ok ? "ok" : "ошибка"}
                  </span>
                ))
              : null}
          </div>
        </header>

        {loading ? <div className="empty-state">Загрузка интерфейса...</div> : null}
        {error ? <div className="error-banner">{error}</div> : null}

        {!loading ? (
          <Routes>
            <Route path="/" element={<WorkspacePage activeCollection={activeCollection} />} />
            <Route
              path="/knowledge-base"
              element={
                <KnowledgeBasePage
                  collections={collections}
                  documents={documents}
                  activeCollectionId={activeCollectionId}
                  onCollectionCreated={loadData}
                  onUploadFinished={loadData}
                />
              }
            />
            <Route path="/services" element={<ServicesPage />} />
            <Route path="/about" element={<AboutPage />} />
          </Routes>
        ) : null}
      </main>
    </div>
  );
}
