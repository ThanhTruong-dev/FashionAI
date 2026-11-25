using System.Security.Cryptography;
using System.Text;
using FashionAI.Core.DTOs.Auth;
using QuestPDF.Drawing;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace FashionAI.API.Services;

public static class MerchantContractPdfGenerator
{
    private const string FontFamilyName = "Noto Serif";
    private static readonly object InitLock = new();
    private static bool _initialized;

    private static void EnsureInitialized()
    {
        if (_initialized) return;
        lock (InitLock)
        {
            if (_initialized) return;
            QuestPDF.Settings.License = LicenseType.Community;

            var fontDir = Path.Combine(AppContext.BaseDirectory, "Assets", "Fonts");
            if (Directory.Exists(fontDir))
            {
                foreach (var fontFile in Directory.GetFiles(fontDir, "*.ttf"))
                {
                    using var stream = File.OpenRead(fontFile);
                    FontManager.RegisterFontFromStream(stream);
                }
            }

            _initialized = true;
        }
    }

    public static byte[] Generate(
        MerchantContractDto contract,
        string? shopName = null,
        string? legalName = null,
        string? contactPhone = null)
    {
        EnsureInitialized();

        var sha256 = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(contract.Content))).ToLowerInvariant();
        var cleanShop = TrimOptional(shopName, 200);
        var cleanLegal = TrimOptional(legalName, 150);
        var cleanPhone = TrimOptional(contactPhone, 30);

        var lines = (contract.Content ?? string.Empty)
            .Replace("\r\n", "\n")
            .Split('\n');

        var bodyLines = lines
            .SkipWhile(line =>
                string.IsNullOrWhiteSpace(line) ||
                line.Trim().StartsWith("THỎA THUẬN HỢP TÁC", StringComparison.OrdinalIgnoreCase) ||
                line.Trim().StartsWith("HỢP ĐỒNG HỢP TÁC", StringComparison.OrdinalIgnoreCase) ||
                line.Trim().StartsWith("Phiên bản:", StringComparison.OrdinalIgnoreCase))
            .ToList();

        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.MarginTop(2.0f, Unit.Centimetre);
                page.MarginBottom(2.0f, Unit.Centimetre);
                page.MarginLeft(2.5f, Unit.Centimetre);
                page.MarginRight(2.0f, Unit.Centimetre);
                page.PageColor(Colors.White);
                page.DefaultTextStyle(style => style
                    .FontFamily(FontFamilyName)
                    .FontSize(11)
                    .LineHeight(1.45f)
                    .FontColor("#1A1A1A"));

                page.Content().Column(col =>
                {
                    // Quốc hiệu & Tiêu ngữ chuẩn văn bản hành chính Việt Nam
                    col.Item().AlignCenter().Text("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM")
                        .Bold().FontSize(11.5f);
                    col.Item().AlignCenter().Text("Độc lập - Tự do - Hạnh phúc")
                        .Bold().FontSize(11.5f);
                    col.Item().PaddingTop(3).AlignCenter().Width(135).LineHorizontal(0.9f).LineColor("#1A1A1A");

                    col.Item().PaddingTop(10).AlignRight().Text(text =>
                    {
                        text.Span($"Phiên bản: {contract.Version}  |  Hiệu lực từ ngày 22/11/2026")
                            .Italic().FontSize(9.5f).FontColor("#444444");
                    });

                    // Tiêu đề thỏa thuận
                    col.Item().PaddingTop(14).AlignCenter().Text("THỎA THUẬN HỢP TÁC")
                        .Bold().FontSize(14).FontColor("#111111");
                    col.Item().PaddingTop(2).PaddingBottom(12).AlignCenter()
                        .Text("NHÀ BÁN HÀNG FASHIONAI")
                        .Bold().FontSize(11.5f).FontColor("#111111");

                    // Nếu có thông tin người đăng ký thì hiển thị tóm tắt Bên B ngay đầu văn bản
                    if (!string.IsNullOrEmpty(cleanShop) || !string.IsNullOrEmpty(cleanLegal))
                    {
                        col.Item().PaddingBottom(10).Border(0.6f).BorderColor("#CCCCCC")
                            .Background("#FAFAFA").Padding(10).Column(info =>
                            {
                                info.Item().Text("THÔNG TIN ĐĂNG KÝ BÊN B (NHÀ BÁN HÀNG)")
                                    .Bold().FontSize(10).FontColor("#111111");
                                if (!string.IsNullOrEmpty(cleanShop))
                                    info.Item().PaddingTop(2).Text($"Tên cửa hàng: {cleanShop}").FontSize(10.5f);
                                if (!string.IsNullOrEmpty(cleanLegal))
                                    info.Item().PaddingTop(1).Text($"Người đại diện: {cleanLegal}").FontSize(10.5f);
                                if (!string.IsNullOrEmpty(cleanPhone))
                                    info.Item().PaddingTop(1).Text($"Số điện thoại liên hệ: {cleanPhone}").FontSize(10.5f);
                            });
                    }

                    // Nội dung các điều khoản
                    foreach (var rawLine in bodyLines)
                    {
                        var trimmed = rawLine.Trim();
                        if (string.IsNullOrEmpty(trimmed))
                            continue;

                        if (trimmed.StartsWith("ĐIỀU ", StringComparison.OrdinalIgnoreCase))
                        {
                            col.Item().PaddingTop(10).PaddingBottom(3).Text(trimmed)
                                .Bold().FontSize(11).FontColor("#1A1A1A");
                        }
                        else if (trimmed.StartsWith("- ", StringComparison.Ordinal))
                        {
                            col.Item().PaddingLeft(12).PaddingBottom(3).Text(trimmed).Justify();
                        }
                        else
                        {
                            col.Item().PaddingBottom(4).Text(trimmed).Justify();
                        }
                    }

                    // Khối chữ ký 2 bên
                    col.Item().PaddingTop(20).ShowEntire().Row(row =>
                    {
                        row.RelativeItem().Column(left =>
                        {
                            left.Item().AlignCenter().Text("ĐẠI DIỆN BÊN A").Bold().FontSize(10.5f);
                            left.Item().AlignCenter().Text("(Nền tảng FashionAI)").Italic().FontSize(9.5f).FontColor("#444444");
                            left.Item().PaddingTop(22).AlignCenter().Text("HỆ THỐNG FASHIONAI").Bold().FontSize(10).FontColor("#111111");
                            left.Item().AlignCenter().Text("Xác thực điện tử tự động").Italic().FontSize(9).FontColor("#555555");
                        });

                        row.ConstantItem(20);

                        row.RelativeItem().Column(right =>
                        {
                            right.Item().AlignCenter().Text("ĐẠI DIỆN BÊN B").Bold().FontSize(10.5f);
                            right.Item().AlignCenter().Text("(Nhà bán hàng)").Italic().FontSize(9.5f).FontColor("#444444");
                            right.Item().PaddingTop(22).AlignCenter()
                                .Text(!string.IsNullOrEmpty(cleanLegal) ? cleanLegal : "Xác nhận giao kết điện tử")
                                .Bold().FontSize(10);
                            if (!string.IsNullOrEmpty(cleanShop))
                                right.Item().AlignCenter().Text(cleanShop).Italic().FontSize(9).FontColor("#555555");
                            else
                                right.Item().AlignCenter().Text("(Ký điện tử qua tài khoản FashionAI)").Italic().FontSize(9).FontColor("#555555");
                        });
                    });

                    // Chứng thực SHA-256 cuối văn bản
                    col.Item().PaddingTop(16).LineHorizontal(0.5f).LineColor("#CCCCCC");
                    col.Item().PaddingTop(5).Text($"Mã kiểm chứng toàn vẹn văn bản (SHA-256): {sha256}")
                        .Italic().FontSize(8.5f).FontColor("#555555");
                });

                page.Footer().PaddingTop(6).Row(footer =>
                {
                    footer.RelativeItem().Text($"FashionAI Studio · Thỏa thuận hợp tác điện tử ({contract.Version})")
                        .FontSize(8.5f).FontColor("#666666");
                    footer.ConstantItem(90).AlignRight().Text(text =>
                    {
                        text.DefaultTextStyle(s => s.FontSize(8.5f).FontColor("#666666"));
                        text.Span("Trang ");
                        text.CurrentPageNumber();
                        text.Span(" / ");
                        text.TotalPages();
                    });
                });
            });
        });

        return document.GeneratePdf();
    }

    private static string? TrimOptional(string? value, int maxLength)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var trimmed = value.Trim();
        return trimmed.Length <= maxLength ? trimmed : trimmed[..maxLength];
    }
}
