FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY FashionAI.API/FashionAI.API.csproj FashionAI.API/
COPY FashionAI.Core/FashionAI.Core.csproj FashionAI.Core/
COPY FashionAI.Infrastructure/FashionAI.Infrastructure.csproj FashionAI.Infrastructure/
RUN dotnet restore FashionAI.API/FashionAI.API.csproj
COPY . .
RUN dotnet publish FashionAI.API/FashionAI.API.csproj -c Release -o /app/publish --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "FashionAI.API.dll"]
