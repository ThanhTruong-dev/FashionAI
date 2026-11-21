using System.Text.RegularExpressions;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static partial class FashionModelConfiguration
{
    public static void Configure(ModelBuilder modelBuilder)
    {
        modelBuilder.HasDefaultSchema("dbo");
        ConfigureAccount(modelBuilder);
        ConfigureCommunity(modelBuilder);
        ConfigureCommerce(modelBuilder);
        ConfigureRecommendation(modelBuilder);
        ConfigurePayments(modelBuilder);

        foreach (var entity in modelBuilder.Model.GetEntityTypes())
        {
            foreach (var property in entity.GetProperties())
            {
                property.SetColumnName(Regex.Replace(property.Name, "(?<!^)(?=[A-Z])", "_").ToLowerInvariant());
            }
        }
    }
}
