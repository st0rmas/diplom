using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace PortOpsService.Migrations
{
    public partial class InitialPortOpsSchema : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "port_ops");

            migrationBuilder.CreateTable(
                name: "branches",
                schema: "port_ops",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ShortName = table.Column<string>(type: "text", nullable: false),
                    FullName = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_branches", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "service_types",
                schema: "port_ops",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Number = table.Column<string>(type: "text", nullable: false),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_service_types", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "vessels",
                schema: "port_ops",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Name = table.Column<string>(type: "text", nullable: false),
                    IMO = table.Column<string>(type: "text", nullable: true),
                    Flag = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_vessels", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "employees",
                schema: "port_ops",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    FullName = table.Column<string>(type: "text", nullable: false),
                    Position = table.Column<string>(type: "text", nullable: false),
                    Email = table.Column<string>(type: "text", nullable: true),
                    BranchId = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_employees", x => x.Id);
                    table.ForeignKey(
                        name: "FK_employees_branches_BranchId",
                        column: x => x.BranchId,
                        principalSchema: "port_ops",
                        principalTable: "branches",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "tariffs",
                schema: "port_ops",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Price = table.Column<decimal>(type: "numeric", nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: true),
                    ServiceTypeId = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_tariffs", x => x.Id);
                    table.ForeignKey(
                        name: "FK_tariffs_service_types_ServiceTypeId",
                        column: x => x.ServiceTypeId,
                        principalSchema: "port_ops",
                        principalTable: "service_types",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "services",
                schema: "port_ops",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Name = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: true),
                    ServiceTypeId = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    TariffId = table.Column<int>(type: "integer", nullable: true),
                    EmployeeId = table.Column<int>(type: "integer", nullable: true),
                    VesselId = table.Column<int>(type: "integer", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_services", x => x.Id);
                    table.ForeignKey(
                        name: "FK_services_employees_EmployeeId",
                        column: x => x.EmployeeId,
                        principalSchema: "port_ops",
                        principalTable: "employees",
                        principalColumn: "Id");
                    table.ForeignKey(
                        name: "FK_services_service_types_ServiceTypeId",
                        column: x => x.ServiceTypeId,
                        principalSchema: "port_ops",
                        principalTable: "service_types",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_services_tariffs_TariffId",
                        column: x => x.TariffId,
                        principalSchema: "port_ops",
                        principalTable: "tariffs",
                        principalColumn: "Id");
                    table.ForeignKey(
                        name: "FK_services_vessels_VesselId",
                        column: x => x.VesselId,
                        principalSchema: "port_ops",
                        principalTable: "vessels",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_branches_FullName",
                schema: "port_ops",
                table: "branches",
                column: "FullName",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_branches_ShortName",
                schema: "port_ops",
                table: "branches",
                column: "ShortName",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_employees_BranchId",
                schema: "port_ops",
                table: "employees",
                column: "BranchId");

            migrationBuilder.CreateIndex(
                name: "IX_employees_FullName",
                schema: "port_ops",
                table: "employees",
                column: "FullName",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_service_types_Name",
                schema: "port_ops",
                table: "service_types",
                column: "Name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_services_EmployeeId",
                schema: "port_ops",
                table: "services",
                column: "EmployeeId");

            migrationBuilder.CreateIndex(
                name: "IX_services_Name",
                schema: "port_ops",
                table: "services",
                column: "Name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_services_Number",
                schema: "port_ops",
                table: "services",
                column: "Number",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_services_ServiceTypeId",
                schema: "port_ops",
                table: "services",
                column: "ServiceTypeId");

            migrationBuilder.CreateIndex(
                name: "IX_services_TariffId",
                schema: "port_ops",
                table: "services",
                column: "TariffId");

            migrationBuilder.CreateIndex(
                name: "IX_services_VesselId",
                schema: "port_ops",
                table: "services",
                column: "VesselId");

            migrationBuilder.CreateIndex(
                name: "IX_tariffs_Name",
                schema: "port_ops",
                table: "tariffs",
                column: "Name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_tariffs_ServiceTypeId",
                schema: "port_ops",
                table: "tariffs",
                column: "ServiceTypeId");

            migrationBuilder.CreateIndex(
                name: "IX_vessels_Name",
                schema: "port_ops",
                table: "vessels",
                column: "Name",
                unique: true);
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "services", schema: "port_ops");
            migrationBuilder.DropTable(name: "employees", schema: "port_ops");
            migrationBuilder.DropTable(name: "tariffs", schema: "port_ops");
            migrationBuilder.DropTable(name: "vessels", schema: "port_ops");
            migrationBuilder.DropTable(name: "branches", schema: "port_ops");
            migrationBuilder.DropTable(name: "service_types", schema: "port_ops");
        }
    }
}
