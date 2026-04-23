import { NavLink } from "react-router-dom";
import type { Collection } from "../types";

type SidebarProps = {
  collections: Collection[];
  activeCollectionId: number | null;
  onSelectCollection: (collectionId: number) => void;
};

export function Sidebar({ collections, activeCollectionId, onSelectCollection }: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand__badge">RAG</div>
        <div>
          <p className="eyebrow">Портовые услуги</p>
          <h1>Ассистент по документам</h1>
        </div>
      </div>

      <nav className="nav">
        <NavLink className={({ isActive }) => `nav__link ${isActive ? "nav__link--active" : ""}`} to="/">
          Рабочее место
        </NavLink>
        <NavLink
          className={({ isActive }) => `nav__link ${isActive ? "nav__link--active" : ""}`}
          to="/knowledge-base"
        >
          База знаний
        </NavLink>
        <NavLink
          className={({ isActive }) => `nav__link ${isActive ? "nav__link--active" : ""}`}
          to="/services"
        >
          Услуги
        </NavLink>
        <NavLink
          className={({ isActive }) => `nav__link ${isActive ? "nav__link--active" : ""}`}
          to="/about"
        >
          О системе
        </NavLink>
      </nav>

      <section className="collections-panel">
        <div className="section-heading">
          <span>Коллекции</span>
          <span>{collections.length}</span>
        </div>

        <div className="collection-list">
          {collections.length === 0 ? (
            <div className="empty-tile">Создайте первую коллекцию на странице «База знаний».</div>
          ) : (
            collections.map((collection) => (
              <button
                key={collection.id}
                className={`collection-tile ${
                  activeCollectionId === collection.id ? "collection-tile--active" : ""
                }`}
                onClick={() => onSelectCollection(collection.id)}
              >
                <div className="collection-tile__top">
                  <strong>{collection.name}</strong>
                  <span>{collection.document_count} док.</span>
                </div>
                <p>{collection.description || "Подборка документов для поиска и ответов ассистента."}</p>
              </button>
            ))
          )}
        </div>
      </section>
    </aside>
  );
}
