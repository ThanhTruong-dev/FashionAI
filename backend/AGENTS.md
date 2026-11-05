# FashionAI Backend Engineering Standards

These instructions apply to work under `backend/`. Follow them for every code-generation or code-modification task unless the user explicitly gives a conflicting requirement. Preserve existing user changes and inspect the current solution before making assumptions.

## 1. Project Context and Stack

- Backend API: C# / ASP.NET Core Web API, target `net10.0`.
- Solution: `FashionAI.slnx`; projects: `FashionAI.API`, `FashionAI.Core`, and `FashionAI.Infrastructure`.
- Persistence: SQL Server 2022 with Entity Framework Core 10, Code First.
- Cache/session infrastructure: Redis, addressed as `redis:6379` from Docker Compose networks.
- AI service integration: Python 3.11 FastAPI at `http://ai-service:8000` from Docker Compose. The planned AI capabilities include YOLOv8, CLIP, and Google Gemini API. Verify the repository's actual runtime and dependencies before changing them; do not claim a model or integration is implemented unless code confirms it.
- Authentication: JWT Bearer. Hash passwords with BCrypt; never store or log plaintext passwords.

Do not modify the React frontend or the sibling `ai-service/` unless the user explicitly requests work across those boundaries.

## 2. Architecture and Project Boundaries

Keep the existing three-project layered architecture:

- `FashionAI.Core`: domain entities, DTOs, enums, and abstractions/interfaces. Keep this project independent of ASP.NET Core, EF Core providers, and infrastructure implementations.
- `FashionAI.Infrastructure`: `AppDbContext`, EF Core configuration and migrations, repository implementations, and external integrations such as SQL Server, Redis, and Cloudinary.
- `FashionAI.API`: HTTP controllers, request/response concerns, authentication/authorization setup, middleware, dependency injection composition, and API configuration.

Keep controllers thin: validate/authorize the request, call an injected abstraction, and map the result to the API contract. Put business rules outside controllers. Register implementations in the API composition root; do not instantiate services manually inside controllers.

Before adding a file or abstraction, inspect nearby code and reuse established patterns. Do not add an Application project or new architectural layer unless the user requests it or the existing solution has already adopted it.

## 3. REST API and Response Contract

- Version routes under `/api/v1` and use plural resource names, for example `/api/v1/posts`, `/api/v1/products`, and `/api/v1/users/fashion-profile`.
- Use HTTP methods according to REST semantics. Return `200 OK` for successful reads/updates, `201 Created` for resource creation, `400 Bad Request` for invalid input, `401 Unauthorized` for missing/invalid authentication, `403 Forbidden` for insufficient permissions, `404 Not Found` for missing resources, and `500 Internal Server Error` for unexpected failures.
- Every response sent to the frontend, including errors, must use this envelope:

  ```json
  {
    "success": true,
    "message": "Human-readable result",
    "data": {},
    "errors": null
  }
  ```

- Implement the envelope as a reusable generic `ApiResponse<T>` DTO with `Success`, `Message`, `Data`, and `Errors` properties. Use `data: null` and a non-empty `errors` list for failures where applicable. Keep JSON property names in the established API JSON convention (normally camelCase).
- Do not return ad hoc anonymous response shapes from controllers. Keep HTTP status and envelope success state consistent.
- Use request and response DTOs; do not expose EF entities directly from API endpoints. Validate incoming DTOs and return actionable validation errors.

## 4. SQL Server and EF Core

- Use EF Core 10 with the official SQL Server provider. Keep SQL Server table and column names in `PascalCase`, matching C# entity names unless an explicit schema requirement says otherwise.
- Configure relationships, delete behavior, indexes, precision, constraints, and defaults explicitly in `AppDbContext` or established entity configurations. Preserve existing schema behavior when making changes.
- Use `decimal(18,2)` for currency unless the domain requirement specifies another precision. Use SQL Server-compatible date/time types and UTC defaults (for example `datetime2` and `SYSUTCDATETIME()`). Avoid MySQL-specific types, SQL, provider packages, and defaults.
- Read connection strings from configuration/environment variables. In Docker, the SQL Server host is the Compose service name; from the host machine use `127.0.0.1,1433`.
- Development connection-string shape:

  ```text
  Server=127.0.0.1,1433;Database=fashionai_db;User Id=sa;Password=<development-only-secret>;Encrypt=True;TrustServerCertificate=True;
  ```

- Never commit real credentials, tokens, or production secrets. Prefer environment variables and safe `.env.example` placeholders. Do not place secrets in committed `appsettings.json` or logs.
- Migration ownership is centralized: only the team member designated by the user may run `dotnet ef migrations add` or otherwise create/delete migrations. AI agents may implement/update entities, DTOs, interfaces, and model configuration, but must not generate a migration. Clearly report when a migration is required and wait for the designated owner to create it.
- Never apply migrations to production or an external database. Do not delete databases or volumes. Do not enable automatic production migrations.

## 5. Authentication and Authorization

- Configure JWT Bearer authentication and require `Authorization: Bearer <token>` for protected requests.
- JWT claims must include `UserId`, `Email`, and `Role`. Supported role values are exactly `Shopper`, `Merchant`, and `Admin`.
- Protect authenticated controllers/actions with `[Authorize]`; use `[Authorize(Roles = "...")]` for role-restricted operations. Do not rely on frontend route guards for API security.
- Validate tokens using configuration-provided signing credentials and issuer/audience settings as applicable. Never hardcode signing keys or return access tokens in logs.
- Hash passwords with BCrypt and verify them using BCrypt's verification API. Do not encrypt passwords reversibly or implement custom password hashing.

## 6. Error Handling, Logging, and Security

- Handle unexpected exceptions centrally with a Global Exception Handling Middleware or the established ASP.NET Core exception-handler equivalent. Convert exceptions to the standard `ApiResponse<T>` envelope and an appropriate status code.
- Never expose stack traces, SQL/provider details, secrets, or internal exception messages to clients. Include diagnostic details only in structured server-side logs, with sensitive values redacted.
- Use dependency-injected `ILogger<T>`. Do not swallow exceptions silently; log unexpected failures once at the boundary and return a safe error response.
- Apply input validation, authorization, and safe handling of uploaded files/external URLs. Avoid logging sensitive personal data.

## 7. Redis and External Services

- Access Redis through an injected abstraction/service where practical; configure the Docker-network endpoint as `redis:6379` via configuration, not as a scattered hardcoded literal.
- Put Cloudinary, Redis, and other external-service implementations in `FashionAI.Infrastructure`; expose only required abstractions to Core/API.
- Configure credentials and endpoints with environment variables. Handle external-service timeouts and failures without exposing provider details to API clients.

## 8. AI Service Proxy Contract

- The only supported request flow is `React frontend -> authenticated .NET API -> FastAPI at http://ai-service:8000`.
- The frontend must never call FastAPI directly. The .NET API must authenticate/authorize the user before proxying any protected AI request.
- Call FastAPI through an injected, preferably typed `HttpClient`; configure its base URL, timeout, and any credentials via configuration. Propagate cancellation and handle non-success responses safely.
- Define explicit DTOs for the proxy request and response. The planned result contains product IDs, match scores, and an outfit explanation generated with Gemini. Validate and map the response before returning it through `ApiResponse<T>`.
- Do not claim YOLOv8, CLIP, Gemini, or FastAPI functionality is active unless the corresponding implementation and configuration exist. Do not add a direct frontend-to-AI path as a workaround.

## 9. C# Naming and Code Style

- Types, methods, properties, constants exposed as public members, and enums: `PascalCase`.
- Local variables and parameters: `camelCase`.
- Private fields: `_camelCase`.
- Interfaces: `I` prefix followed by `PascalCase` (for example, `IProductRepository`).
- DTO names should describe direction/purpose, such as `CreateProductRequest`, `UpdateProductRequest`, and `ProductResponse`.
- Keep nullable reference types and implicit usings consistent with the project settings. Use `async`/`await` for I/O and suffix asynchronous methods with `Async`.
- Prefer small, focused classes and explicit dependencies. Avoid unnecessary abstractions, duplicate DTOs, and unrelated refactors.

## 10. Required Agent Workflow

1. Read this file and inspect relevant project files, existing routes, entities, DTOs, DI registrations, configuration, and repository status before editing.
2. Summarize the files and behavior in scope when the task involves multiple changes. Preserve unrelated and uncommitted user work.
3. Implement the smallest complete change within the requested project boundary. Do not add dependencies without a demonstrated need.
4. Do not run or create migrations unless the user explicitly designates you as the migration owner. Never connect to production or external databases.
5. Run relevant restore/build/lint/tests when requested and when the required tools are available. Report exact commands and actual results; do not state checks passed if they were not run.
6. In the final response, summarize changed files, API/schema/security implications, checks performed, and any migration or configuration action still required from the designated owner.
