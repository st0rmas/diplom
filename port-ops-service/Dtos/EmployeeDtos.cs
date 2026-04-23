namespace PortOpsService.Dtos;

public record CreateEmployeeDto(string FullName, string Position, string? Email, string BranchName);
public record EmployeeReadDto(
    int Id,
    string FullName,
    string Position,
    string? Email,
    string BranchShortName,
    string BranchFullName,
    DateTime CreatedAt);
