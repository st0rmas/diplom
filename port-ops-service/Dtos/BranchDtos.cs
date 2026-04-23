namespace PortOpsService.Dtos;

public record CreateBranchDto(string ShortName, string FullName);
public record BranchReadDto(int Id, string ShortName, string FullName, DateTime CreatedAt);
