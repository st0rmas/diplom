using PortOpsService.Models;

namespace PortOpsService.Dtos;

public record CreatePortServiceDto(
    string Name,
    string ServiceTypeName,
    string? TariffName,
    string? EmployeeName,
    string? VesselName,
    string? Description);

public record ChangeServiceStatusDto(ServiceStatus TargetStatus);

public record PortServiceReadDto(
    int Id,
    string Number,
    string Name,
    string ServiceTypeName,
    ServiceStatus Status,
    string? TariffName,
    string? EmployeeName,
    string? VesselName,
    string? Description,
    DateTime CreatedAt,
    DateTime UpdatedAt);
