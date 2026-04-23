namespace PortOpsService.Models;

public static class ServiceWorkflow
{
    public static IReadOnlyList<string> AllStatuses =>
        Enum.GetNames<ServiceStatus>();

    public static IReadOnlyDictionary<ServiceStatus, ServiceStatus[]> AllowedTransitions => new Dictionary<ServiceStatus, ServiceStatus[]>
    {
        [ServiceStatus.Черновик] = [ServiceStatus.Подготовка, ServiceStatus.Отменена],
        [ServiceStatus.Подготовка] = [ServiceStatus.ОтправленаНаПодписание, ServiceStatus.Отменена],
        [ServiceStatus.ОтправленаНаПодписание] = [ServiceStatus.Подписана, ServiceStatus.Отменена],
        [ServiceStatus.Подписана] = [ServiceStatus.ВРаботе, ServiceStatus.Отменена],
        [ServiceStatus.ВРаботе] = [ServiceStatus.Завершена, ServiceStatus.Отменена],
        [ServiceStatus.Завершена] = [],
        [ServiceStatus.Отменена] = []
    };
}
