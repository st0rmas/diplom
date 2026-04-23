namespace PortOpsService.Models;

public class PortService
{
    public int Id { get; set; }
    public string? Number { get; set; }
    public string Name { get; set; } = string.Empty;
    public string? Description { get; set; }
    public int ServiceTypeId { get; set; }
    public ServiceType? ServiceType { get; set; }
    public ServiceStatus Status { get; set; } = ServiceStatus.Черновик;
    public int? TariffId { get; set; }
    public Tariff? Tariff { get; set; }
    public int? EmployeeId { get; set; }
    public Employee? Employee { get; set; }
    public int? VesselId { get; set; }
    public Vessel? Vessel { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}
