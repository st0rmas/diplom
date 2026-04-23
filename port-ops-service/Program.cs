using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Storage;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.AspNetCore.Http.Json;
using System.Text.Json.Serialization;
using PortOpsService.Data;
using PortOpsService.Dtos;
using PortOpsService.Models;
using PortOpsService.Services;

var builder = WebApplication.CreateBuilder(args);

var connectionString =
    builder.Configuration.GetConnectionString("PortOpsDb")
    ?? builder.Configuration["PORT_OPS_DB"]
    ?? "Host=postgres;Port=5432;Database=port_rag;Username=postgres;Password=postgres";

builder.Services.AddDbContext<PortOpsDbContext>(options =>
    options
        .UseNpgsql(connectionString)
        .ConfigureWarnings(warnings => warnings.Ignore(RelationalEventId.PendingModelChangesWarning)));
builder.Services.AddScoped<WorkflowService>();
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.Converters.Add(new JsonStringEnumConverter());
});
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(options =>
{
    options.SwaggerEndpoint("/swagger/v1/swagger.json", "Port Ops Service API v1");
    options.RoutePrefix = "swagger";
});

using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<PortOpsDbContext>();
    db.Database.Migrate();
    EnsurePortOpsTables(db);
    EnsurePortOpsColumns(db);
    SeedData.Initialize(db);
    EnsurePortOpsColumns(db);
}

static void EnsurePortOpsTables(PortOpsDbContext db)
{
    var serviceTypesExists = db.Database
        .SqlQueryRaw<int>(
            """
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = 'port_ops' AND table_name = 'service_types'
            LIMIT 1
            """)
        .Any();

    if (serviceTypesExists)
    {
        EnsurePortOpsColumns(db);
        return;
    }

    db.Database.ExecuteSqlRaw("CREATE SCHEMA IF NOT EXISTS port_ops");
    var databaseCreator = db.GetService<IRelationalDatabaseCreator>();
    databaseCreator.CreateTables();

    EnsurePortOpsColumns(db);
}

static void EnsurePortOpsColumns(PortOpsDbContext db)
{
    db.Database.ExecuteSqlRaw("CREATE SCHEMA IF NOT EXISTS port_ops");
    db.Database.ExecuteSqlRaw("""
        ALTER TABLE IF EXISTS port_ops.services
        ADD COLUMN IF NOT EXISTS "Number" text
        """);

    db.Database.ExecuteSqlRaw("""
        CREATE UNIQUE INDEX IF NOT EXISTS "IX_services_Number"
        ON port_ops.services ("Number")
        """);

    var unnamedServices = db.PortServices
        .Where(x => string.IsNullOrWhiteSpace(x.Number))
        .OrderBy(x => x.Id)
        .ToList();

    foreach (var service in unnamedServices)
    {
        service.Number = $"SRV-{service.Id:D4}";
    }

    if (unnamedServices.Count > 0)
    {
        db.SaveChanges();
    }
}

app.MapGet("/health", async (PortOpsDbContext db) =>
{
    var canConnect = await db.Database.CanConnectAsync();
    return Results.Ok(new { status = canConnect ? "ok" : "degraded", database = canConnect });
});

app.MapGet("/", () => Results.Redirect("/swagger"));

app.MapGet("/api/service-types", async (PortOpsDbContext db) =>
    await db.ServiceTypes
        .OrderBy(x => x.Name)
        .Select(x => new ServiceTypeReadDto(x.Id, x.Name, x.Description, x.CreatedAt))
        .ToListAsync());

app.MapGet("/api/service-types/by-name/{name}", async (string name, PortOpsDbContext db) =>
{
    var entity = await db.ServiceTypes.FirstOrDefaultAsync(x => x.Name.ToLower() == name.ToLower());
    return entity is null
        ? Results.NotFound(new { detail = "Тип услуги не найден" })
        : Results.Ok(new ServiceTypeReadDto(entity.Id, entity.Name, entity.Description, entity.CreatedAt));
});

app.MapPost("/api/service-types", async (CreateServiceTypeDto dto, PortOpsDbContext db) =>
{
    var exists = await db.ServiceTypes.AnyAsync(x => x.Name.ToLower() == dto.Name.ToLower());
    if (exists)
    {
        return Results.Conflict(new { detail = "Тип услуги с таким названием уже существует" });
    }

    var entity = new ServiceType
    {
        Name = dto.Name.Trim(),
        Description = dto.Description?.Trim(),
    };
    db.ServiceTypes.Add(entity);
    await db.SaveChangesAsync();
        return Results.Ok(new ServiceTypeReadDto(entity.Id, entity.Name, entity.Description, entity.CreatedAt));
});

app.MapGet("/api/branches", async (PortOpsDbContext db) =>
    await db.Branches
        .OrderBy(x => x.ShortName)
        .Select(x => new BranchReadDto(x.Id, x.ShortName, x.FullName, x.CreatedAt))
        .ToListAsync());

app.MapGet("/api/branches/by-name/{name}", async (string name, PortOpsDbContext db) =>
{
    var normalized = name.ToLower();
    var entity = await db.Branches.FirstOrDefaultAsync(x =>
        x.ShortName.ToLower() == normalized || x.FullName.ToLower() == normalized);
    return entity is null
        ? Results.NotFound(new { detail = "Филиал не найден" })
        : Results.Ok(new BranchReadDto(entity.Id, entity.ShortName, entity.FullName, entity.CreatedAt));
});

app.MapPost("/api/branches", async (CreateBranchDto dto, PortOpsDbContext db) =>
{
    var exists = await db.Branches.AnyAsync(x =>
        x.ShortName.ToLower() == dto.ShortName.ToLower() || x.FullName.ToLower() == dto.FullName.ToLower());
    if (exists)
    {
        return Results.Conflict(new { detail = "Филиал с таким названием уже существует" });
    }

    var entity = new Branch
    {
        ShortName = dto.ShortName.Trim(),
        FullName = dto.FullName.Trim()
    };
    db.Branches.Add(entity);
    await db.SaveChangesAsync();
    return Results.Ok(new BranchReadDto(entity.Id, entity.ShortName, entity.FullName, entity.CreatedAt));
});

app.MapGet("/api/tariffs", async (PortOpsDbContext db) =>
    await db.Tariffs
        .Include(x => x.ServiceType)
        .OrderBy(x => x.Name)
        .Select(x => new TariffReadDto(x.Id, x.Name, x.Price, x.Currency, x.ServiceType!.Name, x.Description, x.CreatedAt))
        .ToListAsync());

app.MapGet("/api/tariffs/by-name/{name}", async (string name, PortOpsDbContext db) =>
{
    var entity = await db.Tariffs.Include(x => x.ServiceType).FirstOrDefaultAsync(x => x.Name.ToLower() == name.ToLower());
    return entity is null
        ? Results.NotFound(new { detail = "Тариф не найден" })
        : Results.Ok(new TariffReadDto(entity.Id, entity.Name, entity.Price, entity.Currency, entity.ServiceType!.Name, entity.Description, entity.CreatedAt));
});

app.MapPost("/api/tariffs", async (CreateTariffDto dto, PortOpsDbContext db) =>
{
    var serviceType = await db.ServiceTypes.FirstOrDefaultAsync(x => x.Name.ToLower() == dto.ServiceTypeName.ToLower());
    if (serviceType is null)
    {
        return Results.NotFound(new { detail = "Тип услуги для тарифа не найден" });
    }

    var exists = await db.Tariffs.AnyAsync(x => x.Name.ToLower() == dto.Name.ToLower());
    if (exists)
    {
        return Results.Conflict(new { detail = "Тариф с таким названием уже существует" });
    }

    var entity = new Tariff
    {
        Name = dto.Name.Trim(),
        Price = dto.Price,
        Currency = dto.Currency.Trim(),
        Description = dto.Description?.Trim(),
        ServiceTypeId = serviceType.Id
    };
    db.Tariffs.Add(entity);
    await db.SaveChangesAsync();
    return Results.Ok(new TariffReadDto(entity.Id, entity.Name, entity.Price, entity.Currency, serviceType.Name, entity.Description, entity.CreatedAt));
});

app.MapGet("/api/employees", async (PortOpsDbContext db) =>
    await db.Employees
        .Include(x => x.Branch)
        .OrderBy(x => x.FullName)
        .Select(x => new EmployeeReadDto(
            x.Id,
            x.FullName,
            x.Position,
            x.Email,
            x.Branch!.ShortName,
            x.Branch.FullName,
            x.CreatedAt))
        .ToListAsync());

app.MapGet("/api/employees/by-branch/{branchName}", async (string branchName, PortOpsDbContext db) =>
{
    var normalized = branchName.ToLower();
    var employees = await db.Employees
        .Include(x => x.Branch)
        .Where(x => x.Branch!.ShortName.ToLower() == normalized || x.Branch.FullName.ToLower() == normalized)
        .OrderBy(x => x.FullName)
        .Select(x => new EmployeeReadDto(
            x.Id,
            x.FullName,
            x.Position,
            x.Email,
            x.Branch!.ShortName,
            x.Branch.FullName,
            x.CreatedAt))
        .ToListAsync();

    return Results.Ok(employees);
});

app.MapGet("/api/employees/by-name/{name}", async (string name, PortOpsDbContext db) =>
{
    var entity = await db.Employees
        .Include(x => x.Branch)
        .FirstOrDefaultAsync(x => x.FullName.ToLower() == name.ToLower());
    return entity is null
        ? Results.NotFound(new { detail = "Сотрудник не найден" })
        : Results.Ok(new EmployeeReadDto(
            entity.Id,
            entity.FullName,
            entity.Position,
            entity.Email,
            entity.Branch!.ShortName,
            entity.Branch.FullName,
            entity.CreatedAt));
});

app.MapPost("/api/employees", async (CreateEmployeeDto dto, PortOpsDbContext db) =>
{
    var exists = await db.Employees.AnyAsync(x => x.FullName.ToLower() == dto.FullName.ToLower());
    if (exists)
    {
        return Results.Conflict(new { detail = "Сотрудник с таким именем уже существует" });
    }

    var normalizedBranch = dto.BranchName.ToLower();
    var branch = await db.Branches.FirstOrDefaultAsync(x =>
        x.ShortName.ToLower() == normalizedBranch || x.FullName.ToLower() == normalizedBranch);
    if (branch is null)
    {
        return Results.NotFound(new { detail = "Филиал не найден" });
    }

    var entity = new Employee
    {
        FullName = dto.FullName.Trim(),
        Position = dto.Position.Trim(),
        Email = dto.Email?.Trim(),
        BranchId = branch.Id
    };
    db.Employees.Add(entity);
    await db.SaveChangesAsync();
    return Results.Ok(new EmployeeReadDto(
        entity.Id,
        entity.FullName,
        entity.Position,
        entity.Email,
        branch.ShortName,
        branch.FullName,
        entity.CreatedAt));
});

app.MapGet("/api/employees/count/by-branch/{branchName}", async (string branchName, PortOpsDbContext db) =>
{
    var normalized = branchName.ToLower();
    var branch = await db.Branches.FirstOrDefaultAsync(x =>
        x.ShortName.ToLower() == normalized || x.FullName.ToLower() == normalized);
    if (branch is null)
    {
        return Results.NotFound(new { detail = "Филиал не найден" });
    }

    var count = await db.Employees.CountAsync(x => x.BranchId == branch.Id);
    return Results.Ok(new
    {
        branchShortName = branch.ShortName,
        branchFullName = branch.FullName,
        employeeCount = count
    });
});

app.MapGet("/api/vessels", async (PortOpsDbContext db) =>
    await db.Vessels
        .OrderBy(x => x.Name)
        .Select(x => new VesselReadDto(x.Id, x.Name, x.IMO, x.Flag, x.CreatedAt))
        .ToListAsync());

app.MapGet("/api/vessels/by-name/{name}", async (string name, PortOpsDbContext db) =>
{
    var entity = await db.Vessels.FirstOrDefaultAsync(x => x.Name.ToLower() == name.ToLower());
    return entity is null
        ? Results.NotFound(new { detail = "Судно не найдено" })
        : Results.Ok(new VesselReadDto(entity.Id, entity.Name, entity.IMO, entity.Flag, entity.CreatedAt));
});

app.MapPost("/api/vessels", async (CreateVesselDto dto, PortOpsDbContext db) =>
{
    var exists = await db.Vessels.AnyAsync(x => x.Name.ToLower() == dto.Name.ToLower());
    if (exists)
    {
        return Results.Conflict(new { detail = "Судно с таким названием уже существует" });
    }

    var entity = new Vessel
    {
        Name = dto.Name.Trim(),
        IMO = dto.IMO?.Trim(),
        Flag = dto.Flag?.Trim()
    };
    db.Vessels.Add(entity);
    await db.SaveChangesAsync();
    return Results.Ok(new VesselReadDto(entity.Id, entity.Name, entity.IMO, entity.Flag, entity.CreatedAt));
});

app.MapGet("/api/service-statuses", () => Results.Ok(ServiceWorkflow.AllStatuses));

app.MapGet("/api/service-workflow", () =>
{
    var transitions = ServiceWorkflow.AllowedTransitions
        .Select(x => new
        {
            from = x.Key.ToString(),
            to = x.Value.Select(status => status.ToString()).ToArray()
        })
        .ToArray();

    return Results.Ok(new
    {
        statuses = ServiceWorkflow.AllStatuses,
        transitions
    });
});

app.MapGet("/api/services", async (PortOpsDbContext db) =>
{
    var services = await db.PortServices
        .Include(x => x.ServiceType)
        .Include(x => x.Tariff)
        .Include(x => x.Employee)
        .Include(x => x.Vessel)
        .OrderByDescending(x => x.CreatedAt)
        .ToListAsync();
    return Results.Ok(services.Select(MapServiceDto));
});

app.MapGet("/api/services/by-name/{name}", async (string name, PortOpsDbContext db) =>
{
    var entity = await db.PortServices
        .Include(x => x.ServiceType)
        .Include(x => x.Tariff)
        .Include(x => x.Employee)
        .Include(x => x.Vessel)
        .FirstOrDefaultAsync(x => x.Name.ToLower() == name.ToLower());

    return entity is null
        ? Results.NotFound(new { detail = "Услуга не найдена" })
        : Results.Ok(MapServiceDto(entity));
});

app.MapPost("/api/services", async (CreatePortServiceDto dto, PortOpsDbContext db) =>
{
    var serviceType = await db.ServiceTypes.FirstOrDefaultAsync(x => x.Name.ToLower() == dto.ServiceTypeName.ToLower());
    if (serviceType is null)
    {
        return Results.NotFound(new { detail = "Тип услуги не найден" });
    }

    if (await db.PortServices.AnyAsync(x => x.Name.ToLower() == dto.Name.ToLower()))
    {
        return Results.Conflict(new { detail = "Услуга с таким названием уже существует" });
    }

    Tariff? tariff = null;
    Employee? employee = null;
    Vessel? vessel = null;

    if (!string.IsNullOrWhiteSpace(dto.TariffName))
    {
        tariff = await db.Tariffs.FirstOrDefaultAsync(x => x.Name.ToLower() == dto.TariffName.ToLower());
        if (tariff is null) return Results.NotFound(new { detail = "Тариф не найден" });
    }

    if (!string.IsNullOrWhiteSpace(dto.EmployeeName))
    {
        employee = await db.Employees.FirstOrDefaultAsync(x => x.FullName.ToLower() == dto.EmployeeName.ToLower());
        if (employee is null) return Results.NotFound(new { detail = "Сотрудник не найден" });
    }

    if (!string.IsNullOrWhiteSpace(dto.VesselName))
    {
        vessel = await db.Vessels.FirstOrDefaultAsync(x => x.Name.ToLower() == dto.VesselName.ToLower());
        if (vessel is null) return Results.NotFound(new { detail = "Судно не найдено" });
    }

    var entity = new PortService
    {
        Number = GenerateServiceNumber(db),
        Name = dto.Name.Trim(),
        Description = dto.Description?.Trim(),
        ServiceTypeId = serviceType.Id,
        TariffId = tariff?.Id,
        EmployeeId = employee?.Id,
        VesselId = vessel?.Id,
        Status = ServiceStatus.Черновик
    };

    db.PortServices.Add(entity);
    await db.SaveChangesAsync();

    return Results.Ok(new PortServiceReadDto(
        entity.Id,
        entity.Number ?? $"SRV-{entity.Id:D4}",
        entity.Name,
        serviceType.Name,
        entity.Status,
        tariff?.Name,
        employee?.FullName,
        vessel?.Name,
        entity.Description,
        entity.CreatedAt,
        entity.UpdatedAt));
});

app.MapPost("/api/services/by-name/{name}/transition", async (
    string name,
    ChangeServiceStatusDto dto,
    PortOpsDbContext db,
    WorkflowService workflowService) =>
{
    var entity = await db.PortServices
        .Include(x => x.ServiceType)
        .Include(x => x.Tariff)
        .Include(x => x.Employee)
        .Include(x => x.Vessel)
        .FirstOrDefaultAsync(x => x.Name.ToLower() == name.ToLower());

    if (entity is null)
    {
        return Results.NotFound(new { detail = "Услуга не найдена" });
    }

    if (!workflowService.CanTransition(entity.Status, dto.TargetStatus))
    {
        return Results.BadRequest(new
        {
            detail = $"Переход из состояния '{entity.Status}' в '{dto.TargetStatus}' запрещён",
            allowedStatuses = workflowService.GetAllowedTransitions(entity.Status)
        });
    }

    entity.Status = dto.TargetStatus;
    entity.UpdatedAt = DateTime.UtcNow;
    await db.SaveChangesAsync();

    return Results.Ok(MapServiceDto(entity));
});

static string GenerateServiceNumber(PortOpsDbContext db)
{
    var maxNumber = db.PortServices
        .Select(x => x.Number)
        .AsEnumerable()
        .Select(value =>
        {
            if (string.IsNullOrWhiteSpace(value)) return 0;
            var digits = new string(value.Where(char.IsDigit).ToArray());
            return int.TryParse(digits, out var number) ? number : 0;
        })
        .DefaultIfEmpty(0)
        .Max();

    return $"SRV-{maxNumber + 1:D4}";
}

static PortServiceReadDto MapServiceDto(PortService entity)
{
    var number = string.IsNullOrWhiteSpace(entity.Number) ? $"SRV-{entity.Id:D4}" : entity.Number;
    return new PortServiceReadDto(
        entity.Id,
        number,
        entity.Name,
        entity.ServiceType?.Name ?? "Не указан",
        entity.Status,
        entity.Tariff?.Name,
        entity.Employee?.FullName,
        entity.Vessel?.Name,
        entity.Description,
        entity.CreatedAt,
        entity.UpdatedAt);
}

app.Run();
