using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace PortOpsService.Data;

public class PortOpsDbContextFactory : IDesignTimeDbContextFactory<PortOpsDbContext>
{
    public PortOpsDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<PortOpsDbContext>();
        var connectionString =
            Environment.GetEnvironmentVariable("PORT_OPS_DB")
            ?? "Host=localhost;Port=5432;Database=port_rag;Username=postgres;Password=postgres";

        optionsBuilder.UseNpgsql(connectionString);
        return new PortOpsDbContext(optionsBuilder.Options);
    }
}
