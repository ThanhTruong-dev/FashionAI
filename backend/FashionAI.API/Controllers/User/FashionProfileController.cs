using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/users/me/fashion-profile")]
public sealed class FashionProfileController(IFashionProfileService fashionProfileService) : ControllerBase
{
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<FashionProfileDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<FashionProfileDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Get(CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
        {
            return Unauthorized(ApiResponse<FashionProfileDto>.Fail("Phiên đăng nhập không hợp lệ."));
        }

        return ToActionResult(await fashionProfileService.GetAsync(userId, cancellationToken));
    }

    [HttpPut]
    [ProducesResponseType(typeof(ApiResponse<FashionProfileDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<FashionProfileDto>), StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Update([FromBody] UpdateFashionProfileDto request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
        {
            return Unauthorized(ApiResponse<FashionProfileDto>.Fail("Phiên đăng nhập không hợp lệ."));
        }

        return ToActionResult(await fashionProfileService.UpdateAsync(userId, request, cancellationToken));
    }

    [HttpGet("summary")]
    [ProducesResponseType(typeof(ApiResponse<FashionProfileSummaryDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<FashionProfileSummaryDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetSummary(CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
        {
            return Unauthorized(ApiResponse<FashionProfileSummaryDto>.Fail("Phiên đăng nhập không hợp lệ."));
        }

        return ToActionResult(await fashionProfileService.GetSummaryAsync(userId, cancellationToken));
    }


    private IActionResult ToActionResult<T>(FashionProfileResult<T> result)
    {
        var response = result.StatusCode >= 400
            ? ApiResponse<T>.Fail(result.Message, result.Errors)
            : ApiResponse<T>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }
}
