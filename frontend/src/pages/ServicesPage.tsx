import { useEffect, useState } from "react";
import { getPortServices, getServiceWorkflow } from "../api";
import type { PortServiceItem, ServiceWorkflowResponse } from "../types";

export function ServicesPage() {
  const [services, setServices] = useState<PortServiceItem[]>([]);
  const [workflow, setWorkflow] = useState<ServiceWorkflowResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async (showLoader: boolean) => {
      if (showLoader) {
        setLoading(true);
      }
      setError(null);
      try {
        const [servicesPayload, workflowPayload] = await Promise.all([getPortServices(), getServiceWorkflow()]);
        setServices(servicesPayload);
        setWorkflow(workflowPayload);
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "Не удалось загрузить данные по услугам");
      } finally {
        if (showLoader) {
          setLoading(false);
        }
      }
    };

    void load(true);
    const intervalId = window.setInterval(() => {
      void load(false);
    }, 5000);

    return () => window.clearInterval(intervalId);
  }, []);

  return (
    <div className="page stack">
      <section className="hero-panel">
        <div className="hero-panel__main">
          <p className="eyebrow">Портальный сервис</p>
          <h2>Услуги и их состояния</h2>
          <p className="hero-copy">
            Здесь можно показать текущие услуги в системе, связанные судна, тарифы, сотрудников и основной workflow
            переходов между статусами.
          </p>
        </div>
        <div className="hero-stats">
          <div className="stat-card">
            <span>Текущих услуг</span>
            <strong>{services.length}</strong>
          </div>
          <div className="stat-card">
            <span>Статусов workflow</span>
            <strong>{workflow?.statuses.length ?? 0}</strong>
          </div>
        </div>
      </section>

      {loading ? <div className="empty-state">Загрузка услуг...</div> : null}
      {error ? <div className="error-banner">{error}</div> : null}

      {!loading ? (
        <>
          <section className="card">
            <div className="card__header">
              <div>
                <p className="eyebrow">Workflow</p>
                <h2>Флоу переходов по услугам</h2>
              </div>
            </div>

            {workflow ? (
              <div className="workflow-grid">
                {workflow.transitions.map((transition) => (
                  <article key={transition.from} className="pipeline-step">
                    <strong>{transition.from}</strong>
                    <p>{transition.to.length ? transition.to.join(", ") : "Переходов нет"}</p>
                  </article>
                ))}
              </div>
            ) : (
              <div className="empty-tile">Workflow пока недоступен.</div>
            )}
          </section>

          <section className="card">
            <div className="card__header">
              <div>
                <p className="eyebrow">Список услуг</p>
                <h2>Какие услуги есть сейчас</h2>
              </div>
            </div>

            {services.length === 0 ? (
              <div className="empty-tile">Услуги пока не созданы.</div>
            ) : (
              <div className="table">
                <div className="table__row table__row--head table__row--services">
                  <span>Номер</span>
                  <span>Услуга</span>
                  <span>Тип</span>
                  <span>Статус</span>
                  <span>Связанные данные</span>
                </div>
                {services.map((service) => (
                  <div key={service.id} className="table__row table__row--services">
                    <span>{service.number}</span>
                    <div>
                      <strong>{service.name}</strong>
                      <p className="muted-text">{service.description || "Без описания"}</p>
                    </div>
                    <span>{service.serviceTypeName}</span>
                    <span>{service.status}</span>
                    <div>
                      <p className="muted-text">Судно: {service.vesselName || "не указано"}</p>
                      <p className="muted-text">Тариф: {service.tariffName || "не указан"}</p>
                      <p className="muted-text">Сотрудник: {service.employeeName || "не указан"}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}
