namespace PortOpsService.Dtos;

public record CreateTariffDto(string Name, decimal Price, string Currency, string ServiceTypeName, string? Description);
public record TariffReadDto(int Id, string Name, decimal Price, string Currency, string ServiceTypeName, string? Description, DateTime CreatedAt);
