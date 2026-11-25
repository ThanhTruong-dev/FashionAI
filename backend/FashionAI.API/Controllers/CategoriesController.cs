using System.ComponentModel.DataAnnotations;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[Authorize(Roles = "Merchant,Admin")]
[ApiController]
[TypeFilter(typeof(FashionAI.API.CatalogResponseFilter))]
[Route("api/v1/categories")]
public class CategoriesController(ICategoryService categoryService) : ControllerBase
{
    [HttpGet]
    [AllowAnonymous]
    public async Task<IActionResult> List(
        [FromQuery] string? search,
        [FromQuery] bool? isActive,
        [FromQuery, Range(1, int.MaxValue)] int? parentCategoryId,
        [FromQuery] bool fashion = false,
        [FromQuery, Range(1, int.MaxValue)] int page = 1,
        [FromQuery, Range(1, 100)] int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        _ = fashion;
        var result = await categoryService.ListAsync(search, isActive, parentCategoryId, page, pageSize, cancellationToken);
        return Ok(new { items = result.Items, total = result.Total, page = result.Page, pageSize = result.PageSize });
    }

    [HttpGet("{id:int:min(1)}")]
    [AllowAnonymous]
    public async Task<IActionResult> Get(int id, CancellationToken cancellationToken)
    {
        var category = await categoryService.GetByIdAsync(id, cancellationToken);
        return category is null ? NotFound() : Ok(category);
    }

    [HttpPost]
    public async Task<IActionResult> Create(CategoryRequest request, CancellationToken cancellationToken)
    {
        var result = await categoryService.CreateAsync(request, cancellationToken);
        if (!result.IsSuccess) return FailureResult(result.StatusCode, result.ErrorMessage);
        return CreatedAtAction(nameof(Get), new { id = result.Data!.Id }, result.Data);
    }

    [HttpPut("{id:int:min(1)}")]
    public async Task<IActionResult> Update(int id, CategoryRequest request, CancellationToken cancellationToken)
    {
        var result = await categoryService.UpdateAsync(id, request, cancellationToken);
        if (!result.IsSuccess) return FailureResult(result.StatusCode, result.ErrorMessage);
        return Ok(result.Data);
    }

    [HttpDelete("{id:int:min(1)}")]
    public async Task<IActionResult> Delete(int id, CancellationToken cancellationToken)
    {
        var result = await categoryService.DeleteAsync(id, cancellationToken);
        if (!result.IsSuccess) return FailureResult(result.StatusCode, result.ErrorMessage);
        return NoContent();
    }

    private IActionResult FailureResult(int statusCode, string? message) => statusCode switch
    {
        404 => NotFound(),
        409 => Conflict(new { message }),
        _ => BadRequest(new { message })
    };
}
