using PortOpsService.Models;

namespace PortOpsService.Services;

public class WorkflowService
{
    public bool CanTransition(ServiceStatus current, ServiceStatus target) =>
        ServiceWorkflow.AllowedTransitions.TryGetValue(current, out var next) && next.Contains(target);

    public IReadOnlyList<string> GetAllowedTransitions(ServiceStatus current) =>
        ServiceWorkflow.AllowedTransitions.TryGetValue(current, out var next)
            ? next.Select(x => x.ToString()).ToList()
            : [];
}
