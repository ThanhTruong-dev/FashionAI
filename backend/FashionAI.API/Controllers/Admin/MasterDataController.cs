using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Admin;

[ApiController]
[Authorize(Roles = "Admin")]
[Route("api/v1/admin/master-data")]
public sealed class MasterDataController(IMasterDataService masterDataService) : ControllerBase
{
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<MasterDataListDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetList([FromQuery] MasterDataQueryDto query, CancellationToken cancellationToken) =>
        ToActionResult(await masterDataService.GetListAsync(query, cancellationToken));

    [HttpGet("summary")]
    [ProducesResponseType(typeof(ApiResponse<MasterDataSummaryDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSummary(CancellationToken cancellationToken) =>
        ToActionResult(await masterDataService.GetSummaryAsync(cancellationToken));

    [HttpGet("{groupType}/{id:int}")]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetById(string groupType, int id, CancellationToken cancellationToken) =>
        ToActionResult(await masterDataService.GetByIdAsync(groupType, id, cancellationToken));

    [HttpPost]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status409Conflict)]
    public async Task<IActionResult> Create([FromBody] CreateMasterDataDto request, CancellationToken cancellationToken) =>
        ToActionResult(await masterDataService.CreateAsync(request, cancellationToken));

    [HttpPut("{groupType}/{id:int}")]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status409Conflict)]
    public async Task<IActionResult> Update(string groupType, int id, [FromBody] UpdateMasterDataDto request, CancellationToken cancellationToken) =>
        ToActionResult(await masterDataService.UpdateAsync(groupType, id, request, cancellationToken));

    [HttpPatch("{groupType}/{id:int}/status")]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<MasterDataDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> UpdateStatus(string groupType, int id, [FromBody] UpdateMasterDataStatusDto request, CancellationToken cancellationToken) =>
        ToActionResult(await masterDataService.UpdateStatusAsync(groupType, id, request, cancellationToken));

    private IActionResult ToActionResult<T>(MasterDataOperationResult<T> result)
    {
        var response = result.Data is null
            ? ApiResponse<T>.Fail(result.Message, result.Errors)
            : ApiResponse<T>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }
}
