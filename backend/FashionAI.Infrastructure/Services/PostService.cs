using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Posts;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class PostService(AppDbContext dbContext) : IPostService
{
    public async Task<PostResponse> CreateAsync(int userId, CreatePostRequest request, CancellationToken cancellationToken)
    {
        if (request.ImageUrls is null || request.Tags is null || string.IsNullOrWhiteSpace(request.Caption))
            throw new PostValidationException("Caption, images, and tags must be valid values.");
        ValidateImages(request.ImageUrls);
        ValidateTagReferences(request.Tags);
        var imageUrls = request.ImageUrls;
        if (imageUrls.Any(string.IsNullOrWhiteSpace) || imageUrls.Any(url => url.Length > 1_000_000))
            throw new PostValidationException("Each image must have a URL or data URL no longer than 1,000,000 characters.");

        var productIds = request.Tags.Select(tag => tag.ProductId).Distinct().ToArray();
        if (productIds.Length > 0 && await dbContext.Products.CountAsync(product => productIds.Contains(product.Id), cancellationToken) != productIds.Length)
            throw new PostValidationException("One or more products do not exist.");

        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        var post = new Post { UserId = userId, Caption = request.Caption.Trim() };
        dbContext.Posts.Add(post);
        await dbContext.SaveChangesAsync(cancellationToken);

        var images = imageUrls.Select((imageUrl, index) => new PostImage { PostId = post.Id, ImageUrl = imageUrl, SortOrder = index }).ToList();
        dbContext.PostImages.AddRange(images);
        await dbContext.SaveChangesAsync(cancellationToken);

        foreach (var tag in request.Tags)
        {
            var image = ResolveImage(images, tag.ImageId, tag.ImageIndex);
            dbContext.PostProductTags.Add(new PostProductTag
            {
                PostId = post.Id,
                PostImageId = image.Id,
                ProductId = tag.ProductId,
                PositionX = tag.PositionX,
                PositionY = tag.PositionY
            });
        }
        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return (await BuildResponses([post.Id], cancellationToken))[0];
    }

    public async Task<PagedPostsResponse> GetPageAsync(int page, int pageSize, int? authorId, CancellationToken cancellationToken)
    {
        var posts = dbContext.Posts.AsNoTracking().Where(post => post.Status == "active" && post.Visibility == "public");
        if (authorId.HasValue) posts = posts.Where(post => post.UserId == authorId.Value);
        var totalCount = await posts.CountAsync(cancellationToken);
        var ids = await posts.OrderByDescending(post => post.CreatedAt).ThenByDescending(post => post.Id)
            .Skip((page - 1) * pageSize).Take(pageSize).Select(post => post.Id).ToListAsync(cancellationToken);
        return new PagedPostsResponse { Items = await BuildResponses(ids, cancellationToken), Page = page, PageSize = pageSize, TotalCount = totalCount };
    }

    public async Task<PostResponse?> GetByIdAsync(int postId, CancellationToken cancellationToken)
    {
        var exists = await dbContext.Posts.AsNoTracking().AnyAsync(post => post.Id == postId && post.Status == "active" && post.Visibility == "public", cancellationToken);
        return exists ? (await BuildResponses([postId], cancellationToken))[0] : null;
    }

    public async Task<PagedPostsResponse> GetSavedPostsAsync(int userId, int page, int pageSize, CancellationToken cancellationToken)
    {
        var query = from save in dbContext.PostSaves.AsNoTracking()
                    join post in dbContext.Posts.AsNoTracking() on save.PostId equals post.Id
                    where save.UserId == userId && post.Status == "active" && post.Visibility == "public"
                    orderby save.CreatedAt descending
                    select post.Id;

        var totalCount = await query.CountAsync(cancellationToken);
        var ids = await query.Skip((page - 1) * pageSize).Take(pageSize).ToListAsync(cancellationToken);
        return new PagedPostsResponse { Items = await BuildResponses(ids, cancellationToken), Page = page, PageSize = pageSize, TotalCount = totalCount };
    }

    public async Task<IReadOnlyList<ProductTagResponse>?> GetTagsAsync(int postId, CancellationToken cancellationToken)
    {
        if (!await dbContext.Posts.AsNoTracking().AnyAsync(post => post.Id == postId && post.Status == "active" && post.Visibility == "public", cancellationToken)) return null;
        return await BuildTagResponses(postId, cancellationToken);
    }

    public async Task<ProductTagResponse?> AddTagAsync(int userId, int postId, AddProductTagRequest request, CancellationToken cancellationToken)
    {
        ValidateTagReferences([new ProductTagRequest { ProductId = request.ProductId, ImageId = request.ImageId, ImageIndex = request.ImageIndex, PositionX = request.PositionX, PositionY = request.PositionY }]);
        var post = await dbContext.Posts.FirstOrDefaultAsync(item => item.Id == postId && item.Status == "active", cancellationToken);
        if (post is null) return null;
        if (post.UserId != userId) throw new UnauthorizedAccessException();
        if (!await dbContext.Products.AnyAsync(product => product.Id == request.ProductId, cancellationToken))
            throw new PostValidationException("Product does not exist.");
        var images = await dbContext.PostImages.Where(image => image.PostId == postId).OrderBy(image => image.SortOrder).ToListAsync(cancellationToken);
        var image = ResolveImage(images, request.ImageId, request.ImageIndex);
        var tag = new PostProductTag { PostId = postId, PostImageId = image.Id, ProductId = request.ProductId, PositionX = request.PositionX, PositionY = request.PositionY };
        dbContext.PostProductTags.Add(tag);
        await dbContext.SaveChangesAsync(cancellationToken);
        return (await BuildTagResponses(postId, cancellationToken)).Single(result => result.TagId == tag.Id);
    }

    public async Task<PostServiceResult> DeleteTagAsync(int userId, int postId, int tagId, CancellationToken cancellationToken)
    {
        var post = await dbContext.Posts.AsNoTracking().FirstOrDefaultAsync(item => item.Id == postId, cancellationToken);
        if (post is null) return new PostServiceResult(false, false);
        if (post.UserId != userId) return new PostServiceResult(true, true);
        var tag = await dbContext.PostProductTags.FirstOrDefaultAsync(item => item.Id == tagId && item.PostId == postId, cancellationToken);
        if (tag is null) return new PostServiceResult(false, false);
        dbContext.PostProductTags.Remove(tag);
        await dbContext.SaveChangesAsync(cancellationToken);
        return new PostServiceResult(true, false);
    }

    private async Task<IReadOnlyList<PostResponse>> BuildResponses(IReadOnlyList<int> postIds, CancellationToken cancellationToken)
    {
        if (postIds.Count == 0) return [];
        var posts = await dbContext.Posts.AsNoTracking().Where(post => postIds.Contains(post.Id))
            .Select(post => new { post.Id, post.Caption, post.UserId, post.CreatedAt, AuthorName = dbContext.UserProfiles.Where(profile => profile.UserId == post.UserId).Select(profile => profile.DisplayName).FirstOrDefault() })
            .ToListAsync(cancellationToken);
        var images = await dbContext.PostImages.AsNoTracking().Where(image => postIds.Contains(image.PostId)).OrderBy(image => image.SortOrder)
            .Select(image => new { image.Id, image.PostId, image.ImageUrl, image.SortOrder }).ToListAsync(cancellationToken);
        var likes = await dbContext.PostLikes.AsNoTracking().Where(like => postIds.Contains(like.PostId)).GroupBy(like => like.PostId).Select(group => new { Id = group.Key, Count = group.Count() }).ToDictionaryAsync(item => item.Id, item => item.Count, cancellationToken);
        var comments = await dbContext.Comments.AsNoTracking().Where(comment => postIds.Contains(comment.PostId) && !comment.IsDeleted).GroupBy(comment => comment.PostId).Select(group => new { Id = group.Key, Count = group.Count() }).ToDictionaryAsync(item => item.Id, item => item.Count, cancellationToken);
        var tagGroups = new Dictionary<int, IReadOnlyList<ProductTagResponse>>();
        foreach (var postId in postIds) tagGroups[postId] = await BuildTagResponses(postId, cancellationToken);
        var orderById = postIds.Select((id, index) => new { id, index }).ToDictionary(item => item.id, item => item.index);
        return posts.Select(post => new PostResponse
        {
            PostId = post.Id, Caption = post.Caption, AuthorId = post.UserId, AuthorName = post.AuthorName ?? "FashionAI user", CreatedAt = post.CreatedAt,
            Images = images.Where(image => image.PostId == post.Id).Select(image => new PostImageResponse { ImageId = image.Id, ImageUrl = image.ImageUrl, ImageIndex = image.SortOrder }).ToList(),
            Tags = tagGroups[post.Id], LikeCount = likes.GetValueOrDefault(post.Id), CommentCount = comments.GetValueOrDefault(post.Id)
        }).OrderBy(post => orderById[post.PostId]).ToList();
    }

    private async Task<IReadOnlyList<ProductTagResponse>> BuildTagResponses(int postId, CancellationToken cancellationToken)
    {
        return await (from tag in dbContext.PostProductTags.AsNoTracking()
                      join product in dbContext.Products.AsNoTracking() on tag.ProductId equals product.Id
                      join image in dbContext.PostImages.AsNoTracking() on tag.PostImageId equals image.Id
                      where tag.PostId == postId
                      orderby tag.Id
                      select new ProductTagResponse
                      {
                          TagId = tag.Id, ProductId = product.Id, ProductName = product.Name,
                          ProductImageUrl = dbContext.ProductImages.Where(productImage => productImage.ProductId == product.Id).OrderBy(productImage => productImage.SortOrder).Select(productImage => productImage.ImageUrl).FirstOrDefault(),
                          PositionX = tag.PositionX, PositionY = tag.PositionY, ImageId = image.Id, ImageIndex = image.SortOrder
                      }).ToListAsync(cancellationToken);
    }

    private static void ValidateImages(IReadOnlyCollection<string> imageUrls)
    {
        if (imageUrls.Count is < 1 or > 6) throw new PostValidationException("A post must include between 1 and 6 images.");
    }

    private static void ValidateTagReferences(IEnumerable<ProductTagRequest> tags)
    {
        foreach (var tag in tags)
        {
            if ((tag.ImageId.HasValue ? 1 : 0) + (tag.ImageIndex.HasValue ? 1 : 0) != 1)
                throw new PostValidationException("Each product tag must specify exactly one of ImageId or ImageIndex.");
            if (tag.PositionX is < 0 or > 1 || tag.PositionY is < 0 or > 1)
                throw new PostValidationException("Tag coordinates must be normalized values between 0 and 1.");
        }
    }

    private static PostImage ResolveImage(IReadOnlyList<PostImage> images, int? imageId, int? imageIndex)
    {
        var image = imageId.HasValue ? images.FirstOrDefault(item => item.Id == imageId.Value) : images.FirstOrDefault(item => item.SortOrder == imageIndex);
        return image ?? throw new PostValidationException("The referenced image does not belong to this post.");
    }
}
