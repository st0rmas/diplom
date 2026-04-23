namespace PortOpsService.Dtos;

public record CreateVesselDto(string Name, string? IMO, string? Flag);
public record VesselReadDto(int Id, string Name, string? IMO, string? Flag, DateTime CreatedAt);
