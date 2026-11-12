import fs from 'node:fs';
import { merchantProducts } from '../frontend/src/mocks/merchantCampaigns.js';
const dir = 'backend/FashionAI.Infrastructure/CatalogMigrations';
const file = fs.readdirSync(dir).find(n => n.endsWith('_AddFashionProductDetails.cs'));
let source = fs.readFileSync(`${dir}/${file}`, 'utf8');
const sql = value => `N'${String(value).replaceAll("'", "''")}'`;
const names = ['Áo sơ mi', 'Áo thun', 'Áo khoác', 'Quần dài', 'Đầm', 'Giày dép', 'Phụ kiện'];
let statements = [];
for (const [index, name] of names.entries()) {
  const slug = `fashion-category-${index + 1}`;
  statements.push(`IF NOT EXISTS (SELECT 1 FROM [dbo].[Categories] WHERE [Slug] = ${sql(slug)})
INSERT INTO [dbo].[Categories] ([CategoryName], [Slug], [IsActive], [CreatedAt]) VALUES (${sql(name)}, ${sql(slug)}, 1, SYSUTCDATETIME());`);
}
for (const product of merchantProducts) {
  const categorySlug = `fashion-category-${names.indexOf(product.category) + 1}`;
  statements.push(`IF NOT EXISTS (SELECT 1 FROM [dbo].[FashionProductDetails] WHERE [Sku] = ${sql(product.sku)})
BEGIN
    INSERT INTO [dbo].[Products] ([ProductName], [Slug], [Description], [Price], [Stock], [CategoryId], [ImageUrl], [IsActive], [CreatedAt])
    VALUES (${sql(product.name)}, ${sql('fashion-demo-' + product.id)}, ${sql(product.description)}, ${product.price}, 0,
        (SELECT [CategoryId] FROM [dbo].[Categories] WHERE [Slug] = ${sql(categorySlug)}), ${sql(product.imageUrl)}, ${product.status === 'Đang bán' ? 1 : 0}, SYSUTCDATETIME());
    INSERT INTO [dbo].[FashionProductDetails] ([ProductId], [Sku], [Style], [Marketplace], [StoreUrl], [ImageUsageConfirmed], [Color])
    VALUES (CONVERT(int, SCOPE_IDENTITY()), ${sql(product.sku)}, ${sql(product.style)}, ${sql(product.marketplace)}, ${sql(product.storeUrl)}, 1, ${sql(product.color)});
END;`);
}
const marker = '        /// <inheritdoc />\n        protected override void Down';
source = source.replace(/\r\n/g, '\n');
if (!source.includes(marker)) throw new Error('Migration marker missing');
// Insert seed SQL at the end of Up, before Down. No existing rows are updated.
const down = source.indexOf(marker);
const endUp = source.lastIndexOf('        }', down);
source = source.slice(0, endUp) + '            // Persist the original six fashion examples once; preserve all existing products.\n' +
  '            migrationBuilder.Sql("""\n' + statements.join('\n\n').split('\n').map(line => '                ' + line).join('\n') + '\n                """);\n' + source.slice(endUp);
fs.writeFileSync(`${dir}/${file}`, source);
