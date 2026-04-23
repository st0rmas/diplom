import { FormEvent, useState } from "react";
import { askQuestion, semanticSearch } from "../api";
import { SourceCard } from "../components/SourceCard";
import type { ChatResponse, Collection, SearchResponse } from "../types";

type WorkspacePageProps = {
  activeCollection: Collection | null;
};

const promptExamples = [
  "Какие типы услуг есть на портале?",
  "Какой список переходов по услугам, какой у них флоу и состояния?",
  "Создай услугу DemoService типа Швартовка для судна Судно123",
  "Переведи услугу DemoService в статус Подготовка",
  "Какие основные тарифы используются?",
  "Сколько сотрудников в филиале СЗФ?",
  "Какой IMO у судна Судно123?",
];

export function WorkspacePage({ activeCollection }: WorkspacePageProps) {
  const [activeTab, setActiveTab] = useState<"assistant" | "search">("assistant");
  const [question, setQuestion] = useState("");
  const [searchText, setSearchText] = useState("");
  const [chatResult, setChatResult] = useState<ChatResponse | null>(null);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [loadingChat, setLoadingChat] = useState(false);
  const [loadingSearch, setLoadingSearch] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk(event: FormEvent) {
    event.preventDefault();
    if (!question.trim()) {
      return;
    }
    setLoadingChat(true);
    setError(null);
    try {
      const response = await askQuestion({
        question: question.trim(),
        collection_id: activeCollection?.id ?? null,
        assistant_mode: "auto",
        allow_tools: true,
        allow_rag: true,
        use_rerank: true,
      });
      setChatResult(response);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Не удалось получить ответ");
    } finally {
      setLoadingChat(false);
    }
  }

  async function handleSearch(event: FormEvent) {
    event.preventDefault();
    if (!activeCollection || !searchText.trim()) {
      return;
    }
    setLoadingSearch(true);
    setError(null);
    try {
      const response = await semanticSearch({
        query: searchText.trim(),
        collection_id: activeCollection.id,
      });
      setSearchResult(response);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Не удалось выполнить поиск");
    } finally {
      setLoadingSearch(false);
    }
  }

  return (
    <div className="page">
      <section className="hero-panel">
        <div className="hero-panel__main">
          <p className="eyebrow">Рабочее место</p>
          <h2>PortMind: ассистент по документам и данным портового сервиса</h2>
          <p className="hero-copy">
            PortMind выбирает маршрут запроса: обращение к инструментам, поиск по документам или комбинированный режим.
            Для ответов по документам используйте коллекцию, а для доменных справочников и сущностей можно задавать
            вопросы сразу.
          </p>
          <div className="hero-collection">
            <span className="hero-collection__label">Выбранная коллекция</span>
            <strong>{activeCollection?.name ?? "Коллекция не выбрана"}</strong>
          </div>
        </div>
        <div className="hero-stats">
              <div className="stat-card">
                <span>Режим работы</span>
                <strong>{activeTab === "assistant" ? "Оркестратор PortMind" : "Семантический поиск"}</strong>
              </div>
          <div className="stat-card">
            <span>Поиск по базе</span>
            <strong>{activeCollection ? "Векторный + MMR" : "Коллекция не выбрана"}</strong>
          </div>
        </div>
      </section>

      <>
        {!activeCollection ? (
          <div className="empty-state">
            Можно уже задавать вопросы по сущностям портального сервиса и вызывать инструменты. Для вопросов по документам
            выберите коллекцию слева.
          </div>
        ) : null}

          <section className="mode-switch">
            <button
              type="button"
              className={`mode-switch__button ${activeTab === "assistant" ? "mode-switch__button--active" : ""}`}
              onClick={() => setActiveTab("assistant")}
            >
              Вопросы к ассистенту
            </button>
            <button
              type="button"
              className={`mode-switch__button ${activeTab === "search" ? "mode-switch__button--active" : ""}`}
              onClick={() => setActiveTab("search")}
            >
              Семантический поиск
            </button>
          </section>

          {activeTab === "assistant" ? (
            <>
              <section className="card card--wide">
                <div className="card__header">
                  <div>
                    <p className="eyebrow">Вопрос к ассистенту</p>
                    <h3>Задайте вопрос по документам или по данным портального сервиса</h3>
                  </div>
                </div>

                <form className="stack" onSubmit={handleAsk}>
                  <textarea
                    className="input input--textarea"
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    placeholder="Например: какие документы нужны для оформления услуги; какие типы услуг есть на портале; сколько сотрудников в филиале СЗФ..."
                  />
                  <div className="prompt-grid">
                    {promptExamples.map((example) => (
                      <button key={example} type="button" className="prompt-chip" onClick={() => setQuestion(example)}>
                        {example}
                      </button>
                    ))}
                  </div>
                  <button className="primary-button" type="submit" disabled={loadingChat}>
                    {loadingChat ? "Формируется ответ..." : "Получить ответ"}
                  </button>
                </form>

                {error ? <div className="error-banner">{error}</div> : null}

                {chatResult ? (
                  <div className="result-block">
                    <div className="result-block__header">
                      <h4>Ответ ассистента</h4>
                      <span>
                        {chatResult.route_debug.route === "tool_only"
                          ? "маршрут: инструменты"
                          : chatResult.route_debug.route === "tool_plus_rag"
                            ? "маршрут: инструменты + документы"
                            : chatResult.route_debug.route === "rag_only"
                              ? "маршрут: документы"
                              : chatResult.route_debug.route}
                      </span>
                    </div>
                    <p className="answer-text">{chatResult.answer}</p>
                    {chatResult.clarification_needed && chatResult.clarification_options.length ? (
                      <div className="clarify-box">
                        {chatResult.clarification_options.map((option) => (
                          <span key={option} className="clarify-chip">
                            {option}
                          </span>
                        ))}
                      </div>
                    ) : null}
                    <div className="debug-strip">
                      <span>dense-кандидаты: {chatResult.retrieval_debug.dense_candidates}</span>
                      <span>взято в ответ: {chatResult.retrieval_debug.returned_k}</span>
                      <span>fusion: {chatResult.retrieval_debug.fusion_mode}</span>
                      <span>coverage: {chatResult.retrieval_debug.coverage.toFixed(2)}</span>
                    </div>
                    <div className="debug-strip">
                      <span>planner: {chatResult.route_debug.pre_router ?? "unknown"}</span>
                      <span>confidence: {chatResult.route_debug.confidence.toFixed(2)}</span>
                      <span>
                        режим: {chatResult.tool_debug?.used ? `инструмент ${chatResult.tool_debug.tool_name}` : chatResult.retrieval_debug.rerank_mode}
                      </span>
                    </div>
                    {chatResult.retrieval_debug.context_preview.length ? (
                      <details className="context-preview">
                        <summary>Что ушло в контекст модели</summary>
                        <div className="context-preview__list">
                          {chatResult.retrieval_debug.context_preview.map((item, index) => (
                            <pre key={`${index}-${item.slice(0, 24)}`}>{item}</pre>
                          ))}
                        </div>
                      </details>
                    ) : null}
                    <details className="context-preview">
                      <summary>Что ушло в LLM на этом маршруте</summary>
                      <div className="context-preview__list">
                        {chatResult.tool_debug?.llm_input_preview.length ? (
                          chatResult.tool_debug.llm_input_preview.map((item, index) => (
                            <pre key={`${index}-${item.slice(0, 24)}`}>{item}</pre>
                          ))
                        ) : chatResult.retrieval_debug.context_preview.length ? (
                          <pre>Для RAG-маршрута в модель ушли вопрос пользователя, системный промпт и показанные выше контекстные фрагменты.</pre>
                        ) : (
                          <pre>Для этого ответа LLM не получила RAG-контекст. Если маршрут инструментальный и ответ детерминированный, модель могла вообще не вызываться.</pre>
                        )}
                      </div>
                    </details>
                  </div>
                ) : null}
              </section>

              <section className="card">
                <div className="card__header">
                  <div>
                    <p className="eyebrow">Источники ответа</p>
                    <h3>Фрагменты, на которые опирался ассистент</h3>
                  </div>
                </div>

                {chatResult?.sources.length ? (
                  <div className="source-grid">
                    {chatResult.sources.map((source) => (
                      <SourceCard key={`${source.document_id}-${source.score}-${source.chunk_text.slice(0, 24)}`} source={source} />
                    ))}
                  </div>
                ) : (
                  <div className="empty-tile">
                    Если ассистент ответит через RAG, здесь появятся использованные источники. Если ответ получен через
                    инструмент, список источников может быть пустым.
                  </div>
                )}
              </section>
            </>
          ) : (
            <section className="card card--wide">
              <div className="card__header">
                <div>
                  <p className="eyebrow">Семантический поиск</p>
                  <h3>Найти фрагменты без генерации ответа</h3>
                </div>
              </div>

              <form className="stack" onSubmit={handleSearch}>
                <input
                  className="input"
                  value={searchText}
                  onChange={(event) => setSearchText(event.target.value)}
                  placeholder="Введите поисковый запрос по документам"
                  disabled={!activeCollection}
                />
                <button className="secondary-button" type="submit" disabled={loadingSearch || !activeCollection}>
                  {loadingSearch ? "Идёт поиск..." : "Выполнить поиск"}
                </button>
              </form>

              {error ? <div className="error-banner">{error}</div> : null}

              {searchResult ? (
                <div className="stack">
                  <div className="debug-strip">
                    <span>результатов: {searchResult.results.length}</span>
                    <span>{searchResult.retrieval_debug.note ?? "Найдены релевантные фрагменты"}</span>
                  </div>
                  {searchResult.retrieval_debug.context_preview.length ? (
                    <details className="context-preview">
                      <summary>Что было бы передано в контекст RAG</summary>
                      <div className="context-preview__list">
                        {searchResult.retrieval_debug.context_preview.map((item, index) => (
                          <pre key={`${index}-${item.slice(0, 24)}`}>{item}</pre>
                        ))}
                      </div>
                    </details>
                  ) : null}
                  <div className="source-grid">
                    {searchResult.results.map((source) => (
                      <SourceCard key={`${source.document_id}-${source.score}-${source.chunk_text.slice(0, 20)}`} source={source} />
                    ))}
                  </div>
                </div>
              ) : (
                <div className="empty-tile">
                  {activeCollection
                    ? "В этом режиме можно искать релевантные фрагменты документов без генерации ответа моделью."
                    : "Для семантического поиска нужно сначала выбрать коллекцию документов."}
                </div>
              )}
            </section>
          )}
      </>
    </div>
  );
}
