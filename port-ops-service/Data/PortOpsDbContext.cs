using Microsoft.EntityFrameworkCore;
using PortOpsService.Models;

namespace PortOpsService.Data;

public class PortOpsDbContext(DbContextOptions<PortOpsDbContext> options) : DbContext(options)
{
    public DbSet<Branch> Branches => Set<Branch>();
    public DbSet<ServiceType> ServiceTypes => Set<ServiceType>();
    public DbSet<Tariff> Tariffs => Set<Tariff>();
    public DbSet<Employee> Employees => Set<Employee>();
    public DbSet<Vessel> Vessels => Set<Vessel>();
    public DbSet<PortService> PortServices => Set<PortService>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.HasDefaultSchema("port_ops");

        modelBuilder.Entity<ServiceType>().ToTable("service_types");
        modelBuilder.Entity<Branch>().ToTable("branches");
        modelBuilder.Entity<Tariff>().ToTable("tariffs");
        modelBuilder.Entity<Employee>().ToTable("employees");
        modelBuilder.Entity<Vessel>().ToTable("vessels");
        modelBuilder.Entity<PortService>().ToTable("services");

        modelBuilder.Entity<Branch>().HasIndex(x => x.ShortName).IsUnique();
        modelBuilder.Entity<Branch>().HasIndex(x => x.FullName).IsUnique();
        modelBuilder.Entity<ServiceType>().HasIndex(x => x.Name).IsUnique();
        modelBuilder.Entity<Tariff>().HasIndex(x => x.Name).IsUnique();
        modelBuilder.Entity<Employee>().HasIndex(x => x.FullName).IsUnique();
        modelBuilder.Entity<Vessel>().HasIndex(x => x.Name).IsUnique();
        modelBuilder.Entity<PortService>().HasIndex(x => x.Name).IsUnique();
        modelBuilder.Entity<PortService>().HasIndex(x => x.Number).IsUnique();

        modelBuilder.Entity<PortService>()
            .Property(x => x.Status)
            .HasConversion<string>();
    }
}
