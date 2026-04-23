namespace PortOpsService.Dtos;

public record CreateServiceTypeDto(string Name, string? Description);
public record ServiceTypeReadDto(int Id, string Name, string? Description, DateTime CreatedAt);
