using System.Net;

namespace FashionAI.Core.Common;

public class AiServiceException : Exception
{
    public HttpStatusCode StatusCode { get; }
    public string ErrorCode { get; }

    public AiServiceException(HttpStatusCode statusCode, string errorCode, string message, Exception? innerException = null)
        : base(message, innerException)
    {
        StatusCode = statusCode;
        ErrorCode = errorCode;
    }
}

public sealed class AiServiceUnavailableException : AiServiceException
{
    public AiServiceUnavailableException(string message, Exception? innerException = null)
        : base(HttpStatusCode.ServiceUnavailable, "ai_service_unavailable", message, innerException)
    {
    }
}

public sealed class AiServiceTimeoutException : AiServiceException
{
    public AiServiceTimeoutException(string message, Exception? innerException = null)
        : base(HttpStatusCode.GatewayTimeout, "ai_service_timeout", message, innerException)
    {
    }
}

