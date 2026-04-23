namespace PortOpsService.Models;

public class Vessel
{
    public int Id { get; set; }
    public string Name { get; set; } = string.Empty;
    public string? IMO { get; set; }
    public string? Flag { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
