using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/reports")]
public sealed class ReportsController(IAdminReportService reportService) : ControllerBase
{
    [HttpPost]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Create([FromBody] CreateReportRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<AdminReportDto>.Fail("Invalid user identity."));

        try
        {
            var report = await reportService.CreateReportAsync(userId, request, cancellationToken);
            return StatusCode(StatusCodes.Status201Created, ApiResponse<AdminReportDto>.Ok(report, "Đã gửi báo cáo vi phạm. Cảm ơn bạn đã đóng góp xây dựng cộng đồng."));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(ApiResponse<AdminReportDto>.Fail(ex.Message));
        }
        catch (KeyNotFoundException ex)
        {
            return NotFound(ApiResponse<AdminReportDto>.Fail(ex.Message));
        }
    }
}

