"""Synthetic catalog for software tests only; no relevance/training labels."""


def mock_products():
    descriptions = [('Dress', 'v-neck wrap dress'), ('Blouse', 'puff sleeves'),
                    ('Dress', 'fitted waist tie belt'), ('Skirt', 'peplum flounces'),
                    ('Trousers', 'wide legs pleated')]
    products = []
    for source, marketplace in [('sql_server', None), ('external', 'shopee'), ('external', 'lazada')]:
        for i, (kind, description) in enumerate(descriptions):
            products.append(dict(product_id=f'{i:03}', source=source, marketplace=marketplace,
                name=f'MOCK {marketplace or source} {kind} {i}', category='clothing',
                price=100000 + i * 10000, currency='VND', availability='available',
                image_url=f'https://catalog.example/{marketplace or source}/{i}.jpg',
                product_url=f'https://catalog.example/{marketplace or source}/{i}',
                attributes=dict(product_type_name=kind, colour_group_name='Black',
                    graphical_appearance_name='Solid', detail_desc=description,
                    styles=['casual'], occasions=['daily'])))
    return products


def mock_request():
    return dict(products=mock_products(), preferences={'colours': ['Black']},
                catalog_status={'sql_server': 'ok', 'external': 'ok'})
