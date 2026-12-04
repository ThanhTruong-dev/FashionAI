using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Shared;

[ApiController]
[AllowAnonymous]
[Route("api/v1/master-data")]
public sealed class MasterDataOptionsController(IMasterDataService masterDataService) : ControllerBase
{
    [HttpGet("{groupType}")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<MasterDataOptionDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetActiveOptions(string groupType, CancellationToken cancellationToken)
    {
        var result = await masterDataService.GetActiveOptionsAsync(groupType, cancellationToken);
        var response = result.Data is null
            ? ApiResponse<IReadOnlyList<MasterDataOptionDto>>.Fail(result.Message, result.Errors)
            : ApiResponse<IReadOnlyList<MasterDataOptionDto>>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }
}
