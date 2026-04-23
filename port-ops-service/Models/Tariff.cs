namespace PortOpsService.Models;

public class Tariff
{
    public int Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public decimal Price { get; set; }
    public string Currency { get; set; } = "RUB";
    public string? Description { get; set; }
    public int ServiceTypeId { get; set; }
    public ServiceType? ServiceType { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
