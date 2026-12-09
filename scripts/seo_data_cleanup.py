"""Safe, idempotent SEO data cleanup script for Zuhraan Perfumes.

Run with --dry-run (default) to preview all changes, or --apply after taking a DB backup.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import app  # noqa: E402
from models import Category, Product, ProductVariant, db  # noqa: E402

CATEGORY_SLUGS = {
    'Eau De Parfum': 'eau-de-parfum',
    'Extrait De Parfum': 'extrait-de-parfum',
    'Premium Collection': 'premium-collection',
    'Upcoming Collection': 'upcoming-collection',
}

PRODUCT_COPY = {
    'sabeen': {
        'short_description': (
            'Sabeen is a warm caramel, vanilla, and date gourmand Eau de Parfum '
            'with a smooth oud, amber, and musk base.'
        ),
        'full_description': (
            '<p><strong>Sabeen by Zuhraan</strong> is a warm gourmand Eau de Parfum crafted for '
            'fragrance lovers who enjoy rich, edible-inspired sweetness balanced by classic Arabian depth. '
            'From the first spray, Sabeen opens with soft rose and creamy vanilla before settling into '
            'an indulgent heart of ripe dates and golden caramel, anchored by oud, amber, and musk.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Rose, Vanilla</li>'
            '<li><strong>Heart Notes:</strong> Date, Caramel</li>'
            '<li><strong>Base Notes:</strong> Oud, Amber, Musk</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>Designed as a versatile unisex gourmand perfume, Sabeen shines on cool evenings, '
            'date nights, winter outings, and festive gatherings like Eid and Diwali. Its sweet caramel-date '
            'character feels comforting and memorable without becoming overpowering.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>Sabeen offers long-lasting wear with strong projection. Apply 2–3 sprays onto moisturised '
            'pulse points (neck, wrists, behind the ears) and lightly on clothing for an enduring trail.</p>'
            '<h3>Frequently Asked Questions</h3>'
            '<p><strong>Is Sabeen very sweet?</strong> It has a smooth, dessert-like caramel and date '
            'sweetness balanced by warm amber, musk, and subtle oud.</p>'
            '<p><strong>What size is available?</strong> Sabeen comes in a 50ml Eau de Parfum bottle.</p>'
        ),
    },
    'zohris': {
        'short_description': (
            'Zohris is a sweet, floral, and fruity Eau de Parfum with choco musk, '
            'berry, jasmine, and patchouli notes.'
        ),
        'full_description': (
            '<p><strong>Zohris by Zuhraan</strong> is a balanced sweet, floral, and fruity Eau de Parfum '
            'loved by those who enjoy a soft, creamy, and feminine scent profile. It opens with a playful '
            'touch of choco musk and bright berries, unfolds into an elegant jasmine heart, and finishes '
            'on a warm, grounded patchouli base.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Choco Musk, Berry</li>'
            '<li><strong>Heart Notes:</strong> Jasmine, Italian Meridian</li>'
            '<li><strong>Base Notes:</strong> Patchouli</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>Ideal for everyday wear, college, brunch, daytime outings, and casual evenings. Zohris '
            'feels approachable, uplifting, and effortless across seasons.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>Formulated for long-lasting performance with strong projection. Mist onto clean, '
            'moisturised skin at pulse points and avoid rubbing your wrists together.</p>'
            '<h3>Frequently Asked Questions</h3>'
            '<p><strong>Can Zohris be worn in summer?</strong> Yes, its fruity-floral balance works well '
            'for daytime and air-conditioned spaces.</p>'
        ),
    },
    'white-oud': {
        'short_description': (
            'White Oud is a mild, fresh Eau de Parfum blending soft oud with '
            'bergamot, peach, rose, jasmine, and white musk.'
        ),
        'full_description': (
            '<p><strong>White Oud by Zuhraan</strong> is a smooth, approachable take on oud—crafted for '
            'daily wear when you want quiet sophistication without heavy smoke. Crisp bergamot and juicy '
            'peach lead into a refined floral heart of rose and jasmine, resting on a clean base of white '
            'musk, amber, and sandalwood.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Bergamot, Peach</li>'
            '<li><strong>Heart Notes:</strong> Rose, Jasmine</li>'
            '<li><strong>Base Notes:</strong> White Musk, Amber, Sandalwood</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>A true all-rounder for office wear, daily commutes, daytime meetings, and smart-casual '
            'evenings. If dark oud feels too intense, White Oud is the ideal starting point.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>Delivers long-lasting wear with a clean, noticeable aura. Spray on pulse points and shirt '
            'collars for steady all-day freshness.</p>'
            '<h3>Frequently Asked Questions</h3>'
            '<p><strong>Is White Oud suitable for office wear in India?</strong> Yes, its soft floral-musk '
            'balance stays fresh and non-intrusive in indoor and warm-weather settings.</p>'
        ),
    },
    'oud-legacy': {
        'short_description': (
            'Oud Legacy is a best-selling Extrait de Parfum blending bold oud and '
            'pink pepper with jasmine, bergamot, and sandalwood.'
        ),
        'full_description': (
            '<p><strong>Oud Legacy by Zuhraan</strong> is a rich Extrait de Parfum built to leave a '
            'lasting impression. It pairs the commanding depth of oud with crisp pink pepper, bright '
            'bergamot, and elegant jasmine before settling into a smooth, creamy sandalwood dry-down.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Oud, Pink Pepper</li>'
            '<li><strong>Heart Notes:</strong> Jasmine, Bergamot</li>'
            '<li><strong>Base Notes:</strong> Sandalwood</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>Made for lovers of woody, spicy Arabic-inspired fragrances. Ideal for evening wear, '
            'weddings, festive celebrations, and formal occasions.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>As an Extrait de Parfum, Oud Legacy offers high concentration, long-lasting staying power, '
            'and strong projection. Two to three sprays on pulse points are enough.</p>'
            '<h3>Frequently Asked Questions</h3>'
            '<p><strong>Why choose Extrait de Parfum?</strong> Extrait carries a higher fragrance oil '
            'concentration than standard sprays, giving deeper richness and longer wear.</p>'
        ),
    },
    'ruh-al-noor': {
        'short_description': (
            'Ruh Al Noor is a soft, fresh floral Eau de Parfum with bergamot, '
            'lemon, fruity notes, musk, and vanilla.'
        ),
        'full_description': (
            '<p><strong>Ruh Al Noor by Zuhraan</strong> is crafted for those who prefer light, fresh, and '
            'elegant fragrances over heavy or overpowering scents. Bright bergamot and lemon open into a '
            'gentle fruity heart, finishing on a clean, comforting base of musk and vanilla.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Bergamot, Lemon</li>'
            '<li><strong>Heart Notes:</strong> Fruity Accords</li>'
            '<li><strong>Base Notes:</strong> Musk, Vanilla</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>An effortless everyday perfume for warm Indian summers, office hours, daytime errands, '
            'and anyone sensitive to loud scents.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>Offers moderate longevity and a soft, personal projection. Reapply lightly midday if '
            'worn in high heat, or mist onto cotton clothing to extend wear.</p>'
        ),
    },
    'vortex': {
        'short_description': (
            'Vortex is a spicy-sweet Extrait de Parfum featuring cardamom, '
            'toffee, caramel, and warm amberwood.'
        ),
        'full_description': (
            '<p><strong>Vortex by Zuhraan</strong> is a bold Extrait de Parfum that balances aromatic '
            'spice with indulgent gourmand sweetness. It opens with the crisp warmth of cardamom, moves '
            'into a creamy heart of toffee and caramel, and finishes on a smooth, woody amberwood base.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Cardamom</li>'
            '<li><strong>Heart Notes:</strong> Toffee, Caramel</li>'
            '<li><strong>Base Notes:</strong> Amberwood</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>Built for confident evening wear, date nights, parties, and cooler weather when spicy-sweet '
            'notes radiate best.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>High-concentration Extrait de Parfum with long-lasting wear and strong projection. Apply '
            'on neck and wrists and let it air dry naturally.</p>'
        ),
    },
    'tabbuk': {
        'short_description': (
            'Tabbuk is a strong, desert-inspired Eau de Parfum with rose, '
            'saffron, amber, cedarwood, patchouli, and agarwood.'
        ),
        'full_description': (
            '<p><strong>Tabbuk by Zuhraan</strong> is a powerful, long-lasting Eau de Parfum inspired by '
            'the warmth and depth of the desert. Exotic saffron and rose open the composition, leading '
            'into an amber, cedarwood, and musk heart over a deep base of patchouli and agarwood (oud).</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Rose, Saffron</li>'
            '<li><strong>Heart Notes:</strong> Amber, Cedarwood, Musk</li>'
            '<li><strong>Base Notes:</strong> Patchouli, Agarwood</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>A statement fragrance for weddings, receptions, festive nights, and lovers of bold '
            'saffron-rose-oud compositions.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>Long-lasting with strong projection. Best applied to pulse points and outer garments '
            '(avoiding delicate light silks).</p>'
        ),
    },
    'husqot': {
        'short_description': (
            'Husqot is a 100ml Premium Collection perfume blending pink pepper, '
            'bergamot, rose, jasmine, oud, and vanilla.'
        ),
        'full_description': (
            '<p><strong>Husqot by Zuhraan</strong> is the flagship 100ml creation in our Premium '
            'Collection—crafted for those who want sophistication, depth, and unmistakable presence. '
            'Spicy pink pepper and crisp bergamot introduce a timeless floral heart of rose and jasmine, '
            'grounded by rich oud and smooth vanilla.</p>'
            '<h3>Fragrance Notes Pyramid</h3>'
            '<ul>'
            '<li><strong>Top Notes:</strong> Pink Pepper, Bergamot</li>'
            '<li><strong>Heart Notes:</strong> Rose, Jasmine</li>'
            '<li><strong>Base Notes:</strong> Oud, Vanilla</li>'
            '</ul>'
            '<h3>Who It Is For &amp; Occasions</h3>'
            '<p>Ideal for signature wear, milestone celebrations, weddings, and gifting. Its 100ml bottle '
            'offers lasting value for daily and special-occasion use.</p>'
            '<h3>Longevity, Projection &amp; How to Wear</h3>'
            '<p>Long-lasting with strong projection. Apply to moisturised skin at pulse points for a '
            'layered trail that evolves over hours.</p>'
        ),
    },
}


def run_cleanup(apply: bool) -> None:
    with app.app_context():
        changes = []

        for name, slug in CATEGORY_SLUGS.items():
            cat = Category.query.filter_by(name=name).first()
            if cat and not cat.slug:
                changes.append(f'Category "{name}" slug: None -> "{slug}"')
                if apply:
                    cat.slug = slug

        bakhoor = Product.query.filter_by(slug='bakhoor-set').first()
        if bakhoor:
            for variant in bakhoor.variants:
                if variant.original_price == 21999.0:
                    changes.append('Bakhoor Set MRP: 21999.0 -> 2199.0')
                    if apply:
                        variant.original_price = 2199.0
                if variant.size and 'bhakhoor' in variant.size.lower():
                    changes.append(f'Bakhoor Set variant size: "{variant.size}" -> "Bakhoor Set"')
                    if apply:
                        variant.size = 'Bakhoor Set'

        for slug, copy in PRODUCT_COPY.items():
            product = Product.query.filter_by(slug=slug).first()
            if product:
                changes.append(f'Product "{slug}": update short_description and full_description')
                if apply:
                    product.short_description = copy['short_description']
                    product.full_description = copy['full_description']

        if not changes:
            print('No pending cleanup changes found.')
            return

        print('Planned changes:' if not apply else 'Applying changes:')
        for item in changes:
            print(' -', item)

        if apply:
            db.session.commit()
            print('All cleanup changes committed.')
        else:
            print('\nDry run complete. Re-run with --apply after backing up your database.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Zuhraan SEO data cleanup')
    parser.add_argument('--apply', action='store_true', help='Commit changes to the database')
    args = parser.parse_args()
    run_cleanup(apply=args.apply)
