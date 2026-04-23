using PortOpsService.Models;

namespace PortOpsService.Data;

public static class SeedData
{
    public static void Initialize(PortOpsDbContext db)
    {
        if (db.ServiceTypes.Any() || db.Branches.Any())
        {
            return;
        }

        var szf = new Branch { ShortName = "СЗФ", FullName = "Северо-Западный филиал" };
        var df = new Branch { ShortName = "ДФ", FullName = "Дальневосточный филиал" };
        db.Branches.AddRange(szf, df);

        var mooring = new ServiceType { Name = "Швартовка", Description = "Услуги по швартовке судна" };
        var pilotage = new ServiceType { Name = "Лоцманская проводка", Description = "Сопровождение судна лоцманом" };
        var cargo = new ServiceType { Name = "Грузовая обработка", Description = "Погрузочно-разгрузочные операции" };

        db.ServiceTypes.AddRange(mooring, pilotage, cargo);

        var employeeA = new Employee
        {
            FullName = "Иван Петров",
            Position = "Менеджер услуг",
            Email = "petrov@port.local",
            Branch = szf
        };
        var employeeB = new Employee
        {
            FullName = "Мария Смирнова",
            Position = "Оператор портала",
            Email = "smirnova@port.local",
            Branch = df
        };

        var vesselA = new Vessel { Name = "Судно123", IMO = "IMO1234567", Flag = "Россия" };
        var vesselB = new Vessel { Name = "Балтик Стар", IMO = "IMO7654321", Flag = "Панама" };

        db.Employees.AddRange(employeeA, employeeB);
        db.Vessels.AddRange(vesselA, vesselB);
        db.SaveChanges();

        var tariffA = new Tariff
        {
            Name = "Тариф Швартовка Базовый",
            Price = 120000m,
            Currency = "RUB",
            Description = "Базовый тариф на швартовку",
            ServiceTypeId = mooring.Id
        };
        var tariffB = new Tariff
        {
            Name = "Тариф Лоцман Стандарт",
            Price = 90000m,
            Currency = "RUB",
            Description = "Стандартный тариф на лоцманскую проводку",
            ServiceTypeId = pilotage.Id
        };

        db.Tariffs.AddRange(tariffA, tariffB);
        db.SaveChanges();

        db.PortServices.Add(new PortService
        {
            Number = "SRV-0001",
            Name = "Заявка-001",
            Description = "Швартовка для демонстрационного судна",
            ServiceTypeId = mooring.Id,
            TariffId = tariffA.Id,
            EmployeeId = employeeA.Id,
            VesselId = vesselA.Id,
            Status = ServiceStatus.Подготовка
        });

        db.SaveChanges();
    }
}
