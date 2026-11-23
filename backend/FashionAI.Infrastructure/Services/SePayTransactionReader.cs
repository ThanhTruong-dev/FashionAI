using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using Microsoft.Extensions.Options;

namespace FashionAI.Infrastructure.Services;

public sealed class SePayTransactionReader(HttpClient http, IOptions<SePayOptions> options) : ISePayTransactionReader
{
    public async Task<SePayWebhookRequest> GetTransactionAsync(long transactionId, CancellationToken ct)
    {
        if (options.Value.Mode != "live")
            throw new PaymentException(409, "Đối soát giao dịch thật chỉ dùng trong chế độ Live.");
        if (string.IsNullOrWhiteSpace(options.Value.ApiToken))
            throw new PaymentException(503, "Chưa cấu hình API Token SePay để đối soát. Không dùng WebhookApiKey thay API Token.");
        if (transactionId <= 0) throw new PaymentException(400, "Mã giao dịch không hợp lệ.");
        using var request = new HttpRequestMessage(HttpMethod.Get,
            new Uri($"https://my.sepay.vn/userapi/transactions/details/{transactionId}"));
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", options.Value.ApiToken.Trim());
        try
        {
            using var response = await http.SendAsync(request, ct);
            if (response.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
                throw new PaymentException(502, "SePay từ chối API Token. Kiểm tra token Live và trạng thái hoạt động.");
            if (response.StatusCode == HttpStatusCode.NotFound)
                throw new PaymentException(404, "Không tìm thấy giao dịch trong tài khoản SePay đã cấu hình.");
            if (!response.IsSuccessStatusCode)
                throw new PaymentException(502, "Chưa truy vấn được giao dịch từ SePay. Vui lòng thử lại sau.");
            var result = await response.Content.ReadFromJsonAsync<SePayTransactionResponse>(cancellationToken: ct);
            if (result is not { Status: 200, Messages.Success: true, Transaction: { } transaction } || transaction.Id != transactionId)
                throw new PaymentException(502, "SePay chưa trả về giao dịch hợp lệ để đối soát.");
            if (transaction.AmountIn <= 0 || transaction.AmountOut != 0 || string.IsNullOrWhiteSpace(transaction.TransactionDate))
                throw new PaymentException(409, "Giao dịch không phải khoản tiền vào hợp lệ.");
            return new SePayWebhookRequest
            {
                Id = transaction.Id, AccountNumber = transaction.AccountNumber, SubAccount = transaction.SubAccount,
                TransferType = "in", TransferAmount = transaction.AmountIn, TransactionDate = transaction.TransactionDate,
                Content = transaction.Content, Code = transaction.Code
            };
        }
        catch (HttpRequestException) { throw new PaymentException(502, "Không kết nối được API SePay. Vui lòng thử lại sau."); }
        catch (JsonException) { throw new PaymentException(502, "Phản hồi giao dịch SePay không đúng định dạng."); }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        { throw new PaymentException(504, "Truy vấn SePay quá thời gian chờ. Vui lòng thử lại sau."); }
    }

    public async Task<IReadOnlyList<SePayWebhookRequest>> ListRecentIncomingAsync(string accountNumber, int limit, CancellationToken ct)
    {
        if (options.Value.Mode != "live" || string.IsNullOrWhiteSpace(options.Value.ApiToken))
            return [];

        var safeLimit = Math.Clamp(limit, 1, 50);
        var url = $"https://my.sepay.vn/userapi/transactions/list?account_number={Uri.EscapeDataString(accountNumber)}&limit={safeLimit}";
        using var request = new HttpRequestMessage(HttpMethod.Get, new Uri(url));
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", options.Value.ApiToken.Trim());

        using var response = await http.SendAsync(request, ct);
        if (!response.IsSuccessStatusCode)
            return [];

        var result = await response.Content.ReadFromJsonAsync<SePayTransactionListResponse>(cancellationToken: ct);
        if (result is not { Status: 200, Messages.Success: true, Transactions: { Count: > 0 } items })
            return [];

        return items
            .Where(t => t.Id > 0 && t.AmountIn > 0 && t.AmountOut == 0 && !string.IsNullOrWhiteSpace(t.TransactionDate))
            .Select(t => new SePayWebhookRequest
            {
                Id = t.Id,
                AccountNumber = t.AccountNumber,
                SubAccount = t.SubAccount,
                TransferType = "in",
                TransferAmount = t.AmountIn,
                TransactionDate = t.TransactionDate,
                Content = t.Content,
                Code = t.Code
            })
            .ToArray();
    }

    private sealed class SePayTransactionListResponse
    {
        public int Status { get; init; }
        public SePayMessages? Messages { get; init; }
        public List<BankTransaction>? Transactions { get; init; }
    }

    private sealed class SePayTransactionResponse
    {
        public int Status { get; init; }
        public SePayMessages? Messages { get; init; }
        public BankTransaction? Transaction { get; init; }
    }
    private sealed class SePayMessages { public bool Success { get; init; } }
    private sealed class BankTransaction
    {
        [JsonNumberHandling(JsonNumberHandling.AllowReadingFromString)]
        public long Id { get; init; }
        [JsonPropertyName("account_number")]
        public string AccountNumber { get; init; } = "";
        [JsonPropertyName("sub_account")]
        public string? SubAccount { get; init; }
        [JsonPropertyName("transaction_date")]
        public string? TransactionDate { get; init; }
        [JsonPropertyName("transaction_content")]
        public string? Content { get; init; }
        public string? Code { get; init; }
        [JsonPropertyName("amount_in"), JsonNumberHandling(JsonNumberHandling.AllowReadingFromString)]
        public decimal AmountIn { get; init; }
        [JsonPropertyName("amount_out"), JsonNumberHandling(JsonNumberHandling.AllowReadingFromString)]
        public decimal AmountOut { get; init; }
    }
}
