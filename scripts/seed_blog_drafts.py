"""Seed 12 SEO-optimized draft blog posts for Zuhraan Perfumes.

All posts are created with status='draft' so the admin can review, add cover images,
and publish on schedule. Idempotent: skips any slug that already exists.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import app  # noqa: E402
from models import BlogPost, db  # noqa: E402
from routes.blog import sanitize_content  # noqa: E402

DRAFT_POSTS = [
    {
        'title': "Attar vs Perfume: What's the Difference and Which Should You Buy?",
        'slug': 'attar-vs-perfume-difference-which-to-buy',
        'category': 'Fragrance Guide',
        'focus_keyword': 'attar vs perfume difference which is better',
        'tags': 'attar, perfume, alcohol-free, roll-on, India',
        'seo_title': 'Attar vs Perfume: Difference & Which to Buy in India',
        'seo_description': (
            'Compare attar vs perfume in India: alcohol-free oil vs spray, longevity, '
            'projection, how to apply (attar kaise lagayein) and which suits you best.'
        ),
        'excerpt': (
            'Should you buy an alcohol-free roll-on attar or an Eau de Parfum spray? '
            'Here is how they differ in longevity, projection, and Indian weather.'
        ),
        'takeaway': (
            'Choose an alcohol-free attar for intimate, all-day skin longevity and travel; '
            'choose Eau de Parfum or Extrait spray for wider projection and layered notes.'
        ),
        'content': """
<p>If you are shopping for a new fragrance in India, one of the first decisions you will face is whether to pick a traditional <strong>attar</strong> or a modern spray <strong>perfume</strong>. Both can smell unforgettable, yet they behave very differently on skin, in humid Indian summers, and across formal or festive occasions.</p>

<h2>What Is an Attar?</h2>
<p>An attar (also known as <em>ittar</em>) is a concentrated, <strong>alcohol-free perfume oil</strong>. Crafted with premium quality aromatic oils, attars do not evaporate in a sharp burst when you apply them. Instead, they sit gently on your skin and warm up gradually with your body heat.</p>
<p>At Zuhraan, our <a href="/product/attar">alcohol-free roll-on Attar</a> (available in 8ml at ₹499 and 12ml at ₹999) is crafted for convenient, pocket-friendly daily wear.</p>

<h2>What Is a Spray Perfume (EDP &amp; Extrait)?</h2>
<p>Modern spray perfumes blend aromatic fragrance oils with perfumer's alcohol and a small amount of water. When sprayed through an atomiser, the alcohol lifts the top notes into the air, creating an immediate scent cloud around you—known as <strong>projection</strong>—before settling into heart and base notes.</p>
<p>You can explore both <a href="/shop">Eau de Parfum and Extrait de Parfum</a> in our online collection, including best sellers like <a href="/product/oud-legacy">Oud Legacy</a> and <a href="/product/white-oud">White Oud</a>.</p>

<h2>Key Differences: Attar vs Perfume</h2>
<ul>
<li><strong>Base Formula:</strong> Attars are oil-based and alcohol-free; perfumes use an alcohol-and-water carrier.</li>
<li><strong>Longevity on Skin:</strong> Attars cling closely to skin for hours because oil evaporates slowly. High-concentration Extraits like <a href="/product/vortex">Vortex</a> also deliver long wear.</li>
<li><strong>Projection &amp; Trail:</strong> Perfumes project further across a room, while attars create an intimate, close-to-skin aura.</li>
<li><strong>Travel &amp; Prayer Use:</strong> Roll-on attars are compact, spill-resistant, and preferred by many for prayer and traditional gatherings.</li>
</ul>

<h2>Attar Kaise Lagayein: How to Apply Attar Properly</h2>
<p>A common mistake people make with roll-on attar is rubbing their wrists together. Friction heats the oil and dulls the top notes.</p>
<ul>
<li>Apply 1–2 light dabs on clean, moisturised pulse points (wrists, sides of the neck, behind the ears).</li>
<li>Let the oil absorb naturally without rubbing.</li>
<li>To scent clothing without staining light fabrics, dab a tiny drop on your fingertips first and lightly pat your collar or cuff.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Which lasts longer in Indian summers, attar or perfume?</h3>
<p>Oil-based attars resist quick evaporation in heat and humidity, making them very reliable on skin. Spraying an Eau de Parfum lightly on cotton clothes also helps extend wear in summer.</p>
<h3>Can I layer attar and perfume together?</h3>
<p>Yes. Applying a complementary attar on your skin first and spraying an EDP over your clothes is a classic way to boost both longevity and projection.</p>
""",
    },
    {
        'title': 'EDP vs Extrait de Parfum vs EDT: Concentration Explained (India Guide)',
        'slug': 'edp-vs-extrait-de-parfum-vs-edt-india',
        'category': 'Fragrance Guide',
        'focus_keyword': 'edp vs extrait de parfum vs edt India',
        'tags': 'edp, extrait de parfum, edt, concentration, longevity',
        'seo_title': 'EDP vs Extrait de Parfum vs EDT Explained | Zuhraan',
        'seo_description': (
            'Understand EDP vs Extrait de Parfum vs EDT in India: oil concentration, '
            'staying power in heat, and how to pick the right strength for your budget.'
        ),
        'excerpt': (
            'Confused by EDT, EDP, and Extrait de Parfum labels? Learn how oil '
            'concentration changes longevity, projection, and value for Indian weather.'
        ),
        'takeaway': (
            'Choose EDP for versatile daily and office wear; step up to Extrait de Parfum '
            'when you want maximum richness and all-evening staying power.'
        ),
        'content': """
<p>When browsing perfumes online in India, you will see labels like <strong>EDT</strong>, <strong>EDP</strong>, and <strong>Extrait de Parfum</strong>. Those terms are not marketing fluff—they tell you the concentration of aromatic oils in the bottle, which directly shapes how long the scent lasts and how strongly it projects.</p>

<h2>1. Eau de Toilette (EDT)</h2>
<p>Eau de Toilette typically carries a lighter oil concentration (commonly around 5%–15%). Because it contains more alcohol, an EDT opens with a crisp, airy burst that feels refreshing in peak heat, though it usually needs reapplication after 3–5 hours.</p>

<h2>2. Eau de Parfum (EDP)</h2>
<p>Eau de Parfum sits in the sweet spot for most Indian buyers, generally around 15%–20% fragrance oil. It balances noticeable projection with dependable longevity, making it ideal for office hours, daytime errands, and dinner plans.</p>
<p>Popular EDPs in the <a href="/shop">Zuhraan collection</a> include <a href="/product/sabeen">Sabeen</a> (caramel, vanilla, dates), <a href="/product/white-oud">White Oud</a>, <a href="/product/ruh-al-noor">Ruh Al Noor</a>, and <a href="/product/tabbuk">Tabbuk</a>.</p>

<h2>3. Extrait de Parfum (Pure Parfum)</h2>
<p>Extrait de Parfum is the richest common spray concentration (typically 20% or higher). Instead of flashing off quickly, an Extrait unfolds slowly, feels smoother on the skin, and lasts well into the night with fewer sprays.</p>
<p>If you want deep character for evenings or weddings, explore <a href="/product/oud-legacy">Oud Legacy</a> or <a href="/product/vortex">Vortex</a>.</p>

<h2>Which Concentration Should You Choose for Indian Weather?</h2>
<ul>
<li><strong>Hot &amp; Humid Days:</strong> Choose a fresh, light EDP like <a href="/product/ruh-al-noor">Ruh Al Noor</a> or <a href="/product/white-oud">White Oud</a>.</li>
<li><strong>Air-Conditioned Offices:</strong> 2–3 sprays of a balanced EDP keep you polished without overwhelming colleagues.</li>
<li><strong>Evenings, Weddings &amp; Winter:</strong> Extrait de Parfum shines in cooler air and festive settings.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Does Extrait de Parfum always project louder than EDP?</h3>
<p>Not always. Because Extrait has less alcohol, it often sits richer and denser closer to the skin while lasting longer overall.</p>
<h3>Are Zuhraan EDPs and Extraits affordable?</h3>
<p>Yes—most 50ml bottles in our range are priced between ₹999 and ₹1,499, with free shipping on prepaid orders across India.</p>
""",
    },
    {
        'title': 'Best Long-Lasting Perfumes Under ₹1000 and ₹1500 in India',
        'slug': 'best-long-lasting-perfumes-under-1000-1500-india',
        'category': 'Fragrance Guide',
        'focus_keyword': 'best long lasting perfume under 1500 India',
        'tags': 'perfume under 1000, perfume under 1500, long lasting, budget perfume India',
        'seo_title': 'Best Long-Lasting Perfumes Under ₹1000 & ₹1500 in India',
        'seo_description': (
            'Discover long-lasting perfumes under ₹1000 and ₹1500 in India: oud, gourmand, '
            'and fresh EDPs & Extraits plus tips for sasta lekin long-lasting scents.'
        ),
        'excerpt': (
            'You do not need to spend ₹8,000 for a scent that stays from morning to night. '
            'Here is how to pick long-lasting perfumes under ₹1,000 and ₹1,500 in India.'
        ),
        'takeaway': (
            'Look for EDP or Extrait concentrations with heavy base notes like oud, '
            'sandalwood, amber, vanilla, or musk when shopping under ₹1,500.'
        ),
        'content': """
<p>Searching for a <strong>sasta lekin long-lasting perfume</strong> in India can feel frustrating when many budget sprays vanish within an hour. The secret is not the price tag alone—it is choosing the right concentration (EDP, Extrait, or Attar) and base notes built to survive Indian weather.</p>

<h2>What Makes a Budget Perfume Last Longer?</h2>
<ul>
<li><strong>Concentration:</strong> Skip weak body mists and choose Eau de Parfum, Extrait de Parfum, or alcohol-free roll-on attar.</li>
<li><strong>Base Notes:</strong> Woods (oud, sandalwood, cedarwood), resins (amber), musk, and gourmand notes (vanilla, caramel) evaporate much slower than pure citrus.</li>
</ul>

<h2>Best Zuhraan Perfumes Under ₹1,000</h2>
<ul>
<li><strong><a href="/product/oud-legacy">Oud Legacy (50ml Extrait – ₹999):</a></strong> Bold oud and pink pepper balanced with jasmine, bergamot, and warm sandalwood. A standout value for Extrait concentration.</li>
<li><strong><a href="/product/sabeen">Sabeen (50ml EDP – ₹999):</a></strong> Warm gourmand blend of caramel, vanilla, and dates over oud, amber, and musk.</li>
<li><strong><a href="/product/white-oud">White Oud (50ml EDP – ₹999):</a></strong> Soft, office-friendly oud with bergamot, peach, rose, jasmine, and white musk.</li>
<li><strong><a href="/product/zohris">Zohris (50ml EDP – ₹999):</a></strong> Sweet, creamy floral-fruity scent with choco musk, berry, jasmine, and patchouli.</li>
<li><strong><a href="/product/attar">Zuhraan Attar (8ml ₹499 / 12ml ₹999):</a></strong> Alcohol-free roll-on oil for concentrated skin wear.</li>
</ul>

<h2>Best Zuhraan Perfumes Under ₹1,500</h2>
<ul>
<li><strong><a href="/product/vortex">Vortex (50ml Extrait – ₹1,499):</a></strong> Cardamom spice melting into toffee, caramel, and amberwood—ideal for date nights.</li>
<li><strong><a href="/product/tabbuk">Tabbuk (50ml EDP – ₹1,499):</a></strong> Rich saffron, rose, amber, cedarwood, patchouli, and agarwood for weddings and festive evenings.</li>
<li><strong><a href="/product/ruh-al-noor">Ruh Al Noor (50ml EDP – ₹1,499):</a></strong> Soft, fresh bergamot, lemon, fruity notes, musk, and vanilla for daily wear.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Is Cash on Delivery available on orders under ₹1,000?</h3>
<p>Yes, COD is available across India (₹100 COD charge), while prepaid orders enjoy free shipping.</p>
<h3>Which under-₹1,000 perfume is best for gifting?</h3>
<p><a href="/product/white-oud">White Oud</a> and <a href="/product/oud-legacy">Oud Legacy</a> are versatile crowd-pleasers at ₹999.</p>
""",
    },
    {
        'title': 'Long Lasting Perfume Tips: How to Make Your Perfume Last Longer',
        'slug': 'how-to-make-perfume-last-longer',
        'category': 'Perfume Care',
        'focus_keyword': 'long lasting perfume for men',
        'tags': 'long lasting perfume, long lasting perfume for men, perfume tips, pulse points, India',
        'seo_title': 'Long Lasting Perfume Tips: Make Scent Last Longer | Zuhraan',
        'seo_description': (
            'Practical long lasting perfume tips for men and women in Indian weather: '
            'moisturised skin, pulse points, layering and proper bottle storage.'
        ),
        'excerpt': (
            'Heat and humidity can cut fragrance life short. Follow these 10 simple '
            'habits to get hours more wear from every spray.'
        ),
        'takeaway': (
            'Moisturised skin, unrubbed pulse points, light fabric misting, and dark '
            'wardrobe storage are the easiest ways to double your scent longevity.'
        ),
        'content': """
<p>Even a well-crafted Eau de Parfum or Extrait can fade faster than expected in India's warm, humid climate if it is applied to dry skin or stored on a sunny dresser. These ten practical habits help your fragrance stay noticeable from morning through evening.</p>

<h2>1. Apply Right After a Shower</h2>
<p>Clean, slightly warm skin absorbs fragrance oils better than skin covered in sweat or dust.</p>

<h2>2. Moisturise Before Spraying</h2>
<p>Dry skin lets perfume evaporate quickly. Apply an unscented lotion or a thin dab of petroleum jelly on pulse points before spraying.</p>

<h2>3. Target Warm Pulse Points</h2>
<p>Spray on wrists, sides of the neck, behind the ears, and inner elbows where natural warmth helps diffuse the scent.</p>

<h2>4. Never Rub Your Wrists Together</h2>
<p>Rubbing creates friction that breaks down delicate top notes and shortens the fragrance's evolution. Spray and let it air dry.</p>

<h2>5. Mist Clothes Lightly (Test Delicate Fabrics First)</h2>
<p>Cotton and wool hold fragrance molecules longer than skin. Keep the bottle 5–7 inches away when misting outer garments.</p>

<h2>6. Choose Higher Concentrations for Long Days</h2>
<p>Opt for <a href="/product/oud-legacy">Extrait de Parfum</a> or <a href="/product/attar">alcohol-free Attar</a> when you need all-day staying power.</p>

<h2>7. Layer Complementary Scents</h2>
<p>Pair a soft roll-on attar on skin with a matching spray like <a href="/product/white-oud">White Oud</a> on your shirt.</p>

<h2>8. Store Bottles Away from Heat and Sunlight</h2>
<p>Keep perfumes in a cool, dark cupboard—never in a steamy bathroom or on a sunny windowsill.</p>

<h2>9. Do Not Shake the Bottle</h2>
<p>Shaking introduces air bubbles that can speed up oxidation over time.</p>

<h2>10. Match the Scent to the Season</h2>
<p>Fresh citrus-floral scents like <a href="/product/ruh-al-noor">Ruh Al Noor</a> shine in daytime heat, while richer notes like <a href="/product/sabeen">Sabeen</a> thrive in cooler evenings.</p>

<h2>Frequently Asked Questions</h2>
<h3>Should I keep perfume in the fridge in Indian summers?</h3>
<p>A cool, dark wardrobe away from direct sun is usually enough; extreme temperature swings from a fridge are unnecessary.</p>
""",
    },
    {
        'title': "What Is Oud? A Beginner's Guide to Oud Perfumes",
        'slug': 'what-is-oud-beginners-guide',
        'category': 'Notes & Ingredients',
        'focus_keyword': 'what is oud in perfume beginner guide',
        'tags': 'oud, agarwood, white oud, oud legacy, Arabic perfume',
        'seo_title': "What Is Oud? Beginner's Guide to Oud Perfumes | Zuhraan",
        'seo_description': (
            'Discover what oud (agarwood) is, why it is prized in Indian and Arabic '
            'perfumery, and which beginner-friendly oud perfumes to try first.'
        ),
        'excerpt': (
            'Oud—often called liquid gold—is one of perfumery’s most iconic notes. '
            'Learn what it smells like and how to pick a beginner-friendly oud.'
        ),
        'takeaway': (
            'Start with soft, floral-blended White Oud for daily wear, or step up to '
            'spiced Oud Legacy and Tabbuk for rich evening depth.'
        ),
        'content': """
<p>Walk into any Indian or Middle Eastern fragrance conversation and you will hear the word <strong>oud</strong> (agarwood). Revered for centuries as "liquid gold," oud brings warmth, smoke, woodiness, and remarkable staying power to perfumes and attars.</p>

<h2>Where Does Oud Come From?</h2>
<p>Natural oud comes from the resinous heartwood of <em>Aquilaria</em> trees. When the tree's wood develops dark, aromatic resin, it yields one of the rarest, most complex scent materials in the world. Modern perfumery also crafts refined oud accords so everyone can enjoy its woody richness at accessible prices.</p>

<h2>What Does Oud Smell Like?</h2>
<p>Oud is multi-layered: woody, warm, slightly smoky, balsamic, and earthy. Depending on what it is paired with—rose, saffron, pink pepper, vanilla, or white musk—oud can feel either bold and regal or clean and modern.</p>

<h2>Best Oud Perfumes for Beginners in India</h2>
<ul>
<li><strong>For Daily &amp; Office Wear:</strong> <a href="/product/white-oud">White Oud</a> softens oud with bergamot, peach, rose, jasmine, and white musk—fresh, smooth, and never overpowering.</li>
<li><strong>For Spiced Woody Character:</strong> <a href="/product/oud-legacy">Oud Legacy</a> pairs bold oud and pink pepper with jasmine, bergamot, and sandalwood in Extrait concentration.</li>
<li><strong>For Desert-Inspired Richness:</strong> <a href="/product/tabbuk">Tabbuk</a> layers saffron and rose over amber, cedarwood, patchouli, and agarwood.</li>
<li><strong>For Oud + Vanilla Elegance:</strong> <a href="/product/husqot">Husqot (100ml)</a> balances oud and vanilla with rose, jasmine, and bergamot.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Is oud only for men?</h3>
<p>Not at all. Oud is unisex—when blended with rose, vanilla, or white musk, it is widely loved by women as well.</p>
<h3>Can I wear oud in Indian summers?</h3>
<p>Yes—stick to lighter blends like <a href="/product/white-oud">White Oud</a> during the day and save deeper ouds for air-conditioned rooms or evenings.</p>
""",
    },
    {
        'title': 'Gourmand Perfumes Explained: Caramel, Vanilla & Date Notes',
        'slug': 'gourmand-perfumes-explained-caramel-vanilla-dates',
        'category': 'Notes & Ingredients',
        'focus_keyword': 'gourmand perfume notes caramel vanilla explained',
        'tags': 'gourmand perfume, caramel, vanilla, dates, Sabeen, Vortex',
        'seo_title': 'Gourmand Perfumes Explained: Caramel, Vanilla & Dates',
        'seo_description': (
            'What are gourmand perfumes? Explore caramel, vanilla, toffee, and date '
            'notes in Indian perfumery featuring Zuhraan Sabeen and Vortex.'
        ),
        'excerpt': (
            'Gourmand fragrances capture warm, edible-inspired notes like caramel, '
            'vanilla, toffee, and dates. Here is why they are trending in India.'
        ),
        'takeaway': (
            'Pair sweet gourmand notes like caramel and dates with spice or wood '
            '(cardamom, amberwood, oud) so the scent feels refined rather than cloying.'
        ),
        'content': """
<p>Derived from the French word for someone who appreciates fine food, a <strong>gourmand perfume</strong> features warm, dessert-like notes such as vanilla, caramel, toffee, chocolate, coffee, or dates. In India, gourmand scents have surged in popularity for date nights, winter evenings, and festive wear.</p>

<h2>Why Gourmand Notes Feel So Comforting</h2>
<p>Vanilla, caramel, and toffee sit in the heart and base of a fragrance pyramid. Because they are heavier molecules, they linger on skin and fabric for hours, wrapping the wearer in a cozy, inviting aura.</p>

<h2>How Spice and Wood Keep Gourmands Sophisticated</h2>
<p>The best gourmands avoid smelling overly sugary by balancing sweetness with spice, florals, or woods:</p>
<ul>
<li><strong><a href="/product/sabeen">Sabeen (Eau de Parfum – ₹999):</a></strong> Blends rose and creamy vanilla with a rich heart of ripe <strong>dates</strong> and golden <strong>caramel</strong>, grounded by oud, amber, and musk.</li>
<li><strong><a href="/product/vortex">Vortex (Extrait de Parfum – ₹1,499):</a></strong> Opens with aromatic <strong>cardamom</strong> spice before melting into decadent <strong>toffee</strong>, caramel, and smooth amberwood.</li>
</ul>

<h2>When to Wear Gourmand Perfumes in India</h2>
<p>Gourmand scents perform best in cooler evenings, air-conditioned spaces, winter months, and romantic dinners. Two to three sprays are plenty—over-spraying sweet scents in peak afternoon heat can feel heavy.</p>

<h2>Frequently Asked Questions</h2>
<h3>Are gourmand perfumes unisex?</h3>
<p>Yes. Both <a href="/product/sabeen">Sabeen</a> and <a href="/product/vortex">Vortex</a> balance sweetness with woody, spicy bases that suit anyone who enjoys warm scents.</p>
""",
    },
    {
        'title': 'Top, Middle and Base Notes Explained Simply',
        'slug': 'top-middle-base-notes-explained',
        'category': 'Notes & Ingredients',
        'focus_keyword': 'perfume top middle base notes explained simply',
        'tags': 'top notes, middle notes, base notes, fragrance pyramid',
        'seo_title': 'Top, Middle & Base Notes in Perfume Explained | Zuhraan',
        'seo_description': (
            'Learn how top, heart (middle), and base notes unfold on your skin so you '
            'can choose the right perfume online with confidence.'
        ),
        'excerpt': (
            'A perfume changes from the first minute to the sixth hour. Here is how '
            'top, heart, and base notes work together.'
        ),
        'takeaway': (
            'Never judge a perfume by the first 5 minutes—wait for the heart and base '
            'notes, which determine what you actually smell like for most of the day.'
        ),
        'content': """
<p>Have you ever sprayed a perfume, loved the bright citrus opening, and wondered why it smelled warmer and woodier an hour later? That evolution happens because perfumes are built in three layers called the <strong>fragrance pyramid</strong>: top notes, middle (heart) notes, and base notes.</p>

<h2>1. Top Notes (First 5–15 Minutes)</h2>
<p>Top notes are the lightest molecules. They create your first impression—often bright citrus like bergamot and lemon (as in <a href="/product/ruh-al-noor">Ruh Al Noor</a>) or crisp spices like pink pepper (as in <a href="/product/husqot">Husqot</a>). They evaporate quickly to make room for the heart.</p>

<h2>2. Middle / Heart Notes (20 Minutes to 2+ Hours)</h2>
<p>Heart notes form the core personality of the perfume. Common heart notes include rose, jasmine, fruity accords, and warm gourmand notes like toffee and caramel in <a href="/product/vortex">Vortex</a>.</p>

<h2>3. Base Notes (4 to 10+ Hours)</h2>
<p>Base notes are the heaviest, slowest-evaporating ingredients. Woods (oud, sandalwood, cedarwood), resins (amber), musk, patchouli, and vanilla anchor the fragrance and give it staying power—like the agarwood and patchouli base in <a href="/product/tabbuk">Tabbuk</a>.</p>

<h2>How to Read Notes When Buying Online</h2>
<ul>
<li>Check the <strong>base notes</strong> first if longevity is your top priority.</li>
<li>Look at the <strong>heart notes</strong> to know what the scent will smell like for most of the day.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Why should I wait 30 minutes before judging a new scent?</h3>
<p>Waiting 30 minutes allows the alcohol and top notes to settle so you experience the true heart and emerging base on your skin.</p>
""",
    },
    {
        'title': 'How to Use Bakhoor at Home (Step-by-Step + Safety)',
        'slug': 'how-to-use-bakhoor-at-home',
        'category': 'Perfume Care',
        'focus_keyword': 'how to use bakhoor at home without charcoal',
        'tags': 'bakhoor, home fragrance, mabkhara, incense, India',
        'seo_title': 'How to Use Bakhoor at Home (Charcoal & Electric Guide)',
        'seo_description': (
            'Step-by-step guide on how to use bakhoor at home with an electric burner '
            'or charcoal mabkhara, safety tips, and how bakhoor differs from agarbatti.'
        ),
        'excerpt': (
            'New to bakhoor? Learn how to heat bakhoor safely at home using an '
            'electric burner or charcoal mabkhara—and why you never light it directly.'
        ),
        'takeaway': (
            'Never put a direct flame to bakhoor. Use a gentle electric burner or '
            'ash-covered charcoal in a mabkhara for clean, aromatic home fragrance.'
        ),
        'content': """
<p><strong>Bakhoor</strong> consists of aromatic wood chips or compressed blocks infused with rich fragrance oils, resins, and woods. Unlike everyday agarbatti sticks, bakhoor is not meant to be lit directly with a match—it needs gentle indirect heat to release its luxurious aroma.</p>

<h2>Bakhoor vs Regular Incense (Agarbatti)</h2>
<ul>
<li><strong>Agarbatti / Dhoop:</strong> Combustible; you light the tip directly and blow out the flame.</li>
<li><strong>Bakhoor:</strong> Oil-soaked wood or resin; it requires an external heat source (electric bakhoor burner or charcoal disc) underneath to warm the oils slowly.</li>
</ul>

<h2>Method 1: Using an Electric Bakhoor Burner (Without Charcoal)</h2>
<p>An electric burner is clean, convenient, and ideal for modern Indian apartments:</p>
<ol>
<li>Place the electric burner on a flat, heat-resistant surface away from curtains.</li>
<li>Switch it on and let the heating plate warm up for 2–3 minutes.</li>
<li>Place a small pea-sized piece of <a href="/product/bakhoor-set">Zuhraan Bakhoor</a> onto the plate (you can use a tiny square of foil for easier cleanup).</li>
<li>Enjoy the fragrant mist for 15–20 minutes, then switch off the burner so the oils do not overheat.</li>
</ol>

<h2>Method 2: Using a Traditional Charcoal Mabkhara</h2>
<ol>
<li>Hold a charcoal disc with metal tongs over a flame until it sparks.</li>
<li>Place it in your mabkhara and <strong>wait 2–3 minutes</strong> until a fine grey-white ash layer forms.</li>
<li>Set a small piece of bakhoor on top of the ash—never on raw, blazing coal.</li>
</ol>

<h2>Safety Tips</h2>
<p>Always ventilate the room lightly, keep burners out of reach of children and pets, and let charcoal cool completely before disposal.</p>

<h2>Frequently Asked Questions</h2>
<h3>Can I scent my clothes with bakhoor?</h3>
<p>Yes—hold festive garments a safe distance above the rising aromatic smoke for a few seconds so the fabric absorbs the warm woody scent.</p>
""",
    },
    {
        'title': 'Best Perfumes for Summer vs Winter in India',
        'slug': 'best-perfumes-for-summer-vs-winter-india',
        'category': 'Fragrance Guide',
        'focus_keyword': 'best perfume for summer vs winter India',
        'tags': 'summer perfume, winter perfume, India climate, seasonal fragrance',
        'seo_title': 'Best Perfumes for Summer vs Winter in India | Zuhraan',
        'seo_description': (
            'Choose the right perfume for Indian summers vs winters: fresh citrus-floral '
            'EDPs for heat and rich oud & gourmand Extraits for cooler evenings.'
        ),
        'excerpt': (
            'Temperature and humidity dramatically change how a perfume smells. '
            'Here is how to build a simple two-season scent wardrobe for India.'
        ),
        'takeaway': (
            'Wear crisp citrus, soft florals, and White Oud in Indian summers; switch '
            'to spicy-sweet gourmands and rich Extraits in winter and festive evenings.'
        ),
        'content': """
<p>In India, a perfume that feels cozy and inviting in December can feel heavy in May's 42°C heat. Warm air accelerates evaporation and amplifies sweet, dense notes, while cool winter air slows evaporation and lets richer compositions bloom gracefully.</p>

<h2>Best Perfumes for Indian Summers (Fresh &amp; Breathable)</h2>
<p>During hot, humid days, choose clean, citrus, soft floral, or gentle musky profiles that stay refreshing:</p>
<ul>
<li><strong><a href="/product/ruh-al-noor">Ruh Al Noor (EDP):</a></strong> Bright bergamot and lemon with soft fruity notes and clean musk—effortless for daytime heat.</li>
<li><strong><a href="/product/white-oud">White Oud (EDP):</a></strong> Crisp bergamot, peach, rose, and white musk over a mild oud base—polished for office wear.</li>
<li><strong><a href="/product/zohris">Zohris (EDP):</a></strong> Playful berry and jasmine balanced for casual daytime plans.</li>
</ul>

<h2>Best Perfumes for Indian Winters &amp; Evenings (Warm &amp; Rich)</h2>
<p>Cooler evenings and winter months are made for deeper spices, gourmands, and resinous oud:</p>
<ul>
<li><strong><a href="/product/vortex">Vortex (Extrait):</a></strong> Warm cardamom, toffee, caramel, and amberwood that shine in crisp night air.</li>
<li><strong><a href="/product/sabeen">Sabeen (EDP):</a></strong> Cozy caramel, vanilla, and dates over amber and oud.</li>
<li><strong><a href="/product/tabbuk">Tabbuk (EDP)</a> &amp; <a href="/product/oud-legacy">Oud Legacy (Extrait):</a></strong> Bold saffron, rose, pink pepper, and oud for weddings and celebrations.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Can I wear one signature perfume all year in India?</h3>
<p>Yes—<a href="/product/white-oud">White Oud</a> and <a href="/product/husqot">Husqot</a> adapt well across seasons if you adjust the number of sprays (2 sprays in summer, 3–4 in winter).</p>
""",
    },
    {
        'title': 'Perfume Gifting Guide: What to Gift for Eid, Diwali, Weddings and Birthdays',
        'slug': 'perfume-gifting-guide-eid-diwali-weddings',
        'category': 'Gifting',
        'focus_keyword': 'perfume for Eid and Diwali gift India',
        'tags': 'perfume gift, Eid gift, Diwali gift, wedding gift, India',
        'seo_title': 'Perfume Gifting Guide: Eid, Diwali & Weddings | Zuhraan',
        'seo_description': (
            'Find thoughtful perfume and attar gifts under ₹1000–₹1900 for Eid, '
            'Diwali, weddings, and birthdays in India, with scent-matching tips.'
        ),
        'excerpt': (
            'Perfume is one of the most personal gifts you can give. Use this simple '
            'guide to pick the right bottle for Eid, Diwali, weddings, and birthdays.'
        ),
        'takeaway': (
            'Match the gift to their personality: fresh/soft scents for everyday wearers, '
            'gourmands for sweet-scent fans, and oud or bakhoor for traditional celebrations.'
        ),
        'content': """
<p>A well-chosen perfume or attar feels thoughtful, celebratory, and memorable—making it a timeless gift for Eid, Diwali, weddings, anniversaries, and birthdays across India. Here is how to pick the right fragrance without guessing blindly.</p>

<h2>Best Perfume Gifts for Eid &amp; Traditional Celebrations</h2>
<ul>
<li><strong><a href="/product/oud-legacy">Oud Legacy (Extrait – ₹999):</a></strong> Rich oud, pink pepper, jasmine, and sandalwood—a crowd-pleasing classic.</li>
<li><strong><a href="/product/attar">Zuhraan Roll-On Attar (₹499 / ₹999):</a></strong> Alcohol-free, traditional, and easy to carry.</li>
<li><strong><a href="/product/bakhoor-set">Bakhoor Set:</a></strong> Ideal for gifting a warm home fragrance experience.</li>
</ul>

<h2>Best Perfume Gifts for Diwali &amp; Weddings</h2>
<ul>
<li><strong><a href="/product/husqot">Husqot (100ml Premium Collection – ₹1,899):</a></strong> A generous 100ml bottle blending pink pepper, bergamot, rose, jasmine, oud, and vanilla.</li>
<li><strong><a href="/product/tabbuk">Tabbuk (50ml EDP – ₹1,499):</a></strong> Festive saffron, rose, amber, and agarwood suited to wedding receptions.</li>
</ul>

<h2>Best Gifts for Birthdays &amp; Date-Night Fans</h2>
<ul>
<li><strong><a href="/product/sabeen">Sabeen (₹999):</a></strong> Warm caramel, vanilla, and dates for anyone who loves sweet gourmands.</li>
<li><strong><a href="/product/zohris">Zohris (₹999):</a></strong> Soft, floral-fruity everyday charm.</li>
<li><strong><a href="/product/white-oud">White Oud (₹999):</a></strong> Safe, sophisticated daily-wear gift when you are unsure of their taste.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Do you support bulk or wedding gifting orders?</h3>
<p>Yes! Visit our <a href="/contact">Contact page</a> and choose "Gifts &amp; Custom" to share your event quantity and timeline.</p>
""",
    },
    {
        'title': 'How to Choose a Perfume That Suits Your Skin and Personality',
        'slug': 'how-to-choose-perfume-skin-type-personality',
        'category': 'Fragrance Guide',
        'focus_keyword': 'how to choose perfume by skin type India',
        'tags': 'choose perfume, skin type, fragrance personality, India',
        'seo_title': 'How to Choose a Perfume by Skin Type & Personality | Zuhraan',
        'seo_description': (
            'Learn how dry vs oily skin affects perfume longevity and how to match '
            'woody, floral, fresh, or gourmand scents to your personality.'
        ),
        'excerpt': (
            'Why does a perfume smell amazing on your friend yet fade quickly on you? '
            'Skin moisture, climate, and personal style all play a role.'
        ),
        'takeaway': (
            'Dry skin needs moisturiser plus richer EDP/Extrait or attar oils; match '
            'your scent family—fresh, floral, gourmand, or oud—to where you wear it most.'
        ),
        'content': """
<p>Choosing a perfume online becomes much easier once you understand two things: how your <strong>skin type</strong> holds fragrance, and which <strong>scent family</strong> matches your daily lifestyle.</p>

<h2>1. How Skin Type Affects Longevity</h2>
<ul>
<li><strong>Dry Skin:</strong> Fragrance evaporates faster because there is less natural oil to bind to. Always moisturise first and lean toward richer concentrations like <a href="/product/oud-legacy">Extrait de Parfum</a> or <a href="/product/attar">roll-on Attar</a>.</li>
<li><strong>Oily / Combination Skin:</strong> Natural skin oils hold scent longer, though heavy sweet notes can amplify in heat. Balanced EDPs like <a href="/product/white-oud">White Oud</a> or <a href="/product/ruh-al-noor">Ruh Al Noor</a> work cleanly.</li>
</ul>

<h2>2. Match Your Fragrance Personality</h2>
<ul>
<li><strong>Calm, Minimal &amp; Everyday:</strong> Choose fresh citrus-floral notes (<a href="/product/ruh-al-noor">Ruh Al Noor</a>, <a href="/product/white-oud">White Oud</a>).</li>
<li><strong>Warm, Approachable &amp; Playful:</strong> Choose sweet gourmand or fruity-floral blends (<a href="/product/sabeen">Sabeen</a>, <a href="/product/zohris">Zohris</a>).</li>
<li><strong>Bold, Confident &amp; Evening-Ready:</strong> Choose spiced gourmands or rich oud (<a href="/product/vortex">Vortex</a>, <a href="/product/tabbuk">Tabbuk</a>, <a href="/product/husqot">Husqot</a>).</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Can I ask Zuhraan for a personal recommendation?</h3>
<p>Yes—message us via our <a href="/contact">Contact page</a> (select "Scent Advice") or WhatsApp, and tell us 2–3 scents you already enjoy.</p>
""",
    },
    {
        'title': 'Where and How to Apply Perfume for Maximum Projection',
        'slug': 'where-and-how-to-apply-perfume-projection',
        'category': 'Perfume Care',
        'focus_keyword': 'where to apply perfume for maximum projection',
        'tags': 'how to apply perfume, projection, sillage, pulse points',
        'seo_title': 'Where & How to Apply Perfume for Best Projection | Zuhraan',
        'seo_description': (
            'Learn the best pulse points, spray distance, and clothing tips to get '
            'balanced projection and sillage without over-spraying.'
        ),
        'excerpt': (
            'Where you spray matters just as much as what you wear. Use these '
            'exact placement tips for clean projection and a memorable scent trail.'
        ),
        'takeaway': (
            'Spray 2–4 times from 5–7 inches away on warm pulse points and outer '
            'shoulders—never rub, and avoid over-spraying in closed spaces.'
        ),
        'content': """
<p><strong>Projection</strong> is how far your perfume radiates from your body, while <strong>sillage</strong> is the subtle trail left behind when you walk past. Applying perfume thoughtfully lets your fragrance project smoothly without overwhelming a room.</p>

<h2>Best Places to Apply Perfume</h2>
<ul>
<li><strong>Sides of the Neck &amp; Behind the Ears:</strong> Warm pulse points that naturally lift the scent upward as you move.</li>
<li><strong>Collarbone &amp; Upper Chest:</strong> Ideal for an even, steady aura throughout the day.</li>
<li><strong>Outer Shoulders / Shirt Collar:</strong> Lightly misting fabric helps scents like <a href="/product/husqot">Husqot</a> and <a href="/product/tabbuk">Tabbuk</a> leave a clean trail.</li>
<li><strong>Inner Elbows &amp; Wrists:</strong> Great for catching whiffs of your own scent—just remember never to rub your wrists together.</li>
</ul>

<h2>How Many Sprays Should You Use?</h2>
<ul>
<li><strong>Office / Daytime:</strong> 2–3 sprays of a clean EDP like <a href="/product/white-oud">White Oud</a> or <a href="/product/ruh-al-noor">Ruh Al Noor</a>.</li>
<li><strong>Evenings / Outdoors:</strong> 3–4 sprays of <a href="/product/vortex">Vortex</a> or <a href="/product/sabeen">Sabeen</a>.</li>
</ul>

<h2>Frequently Asked Questions</h2>
<h3>Should I walk into a perfume mist cloud?</h3>
<p>Spraying into the air and walking through wastes most of the perfume on the floor. Spraying directly from 5–7 inches away onto skin and clothes is far more effective.</p>
""",
    },
]


def seed_drafts() -> None:
    with app.app_context():
        created = 0
        skipped = 0
        for item in DRAFT_POSTS:
            if BlogPost.query.filter_by(slug=item['slug']).first():
                skipped += 1
                continue
            post = BlogPost(
                title=item['title'],
                slug=item['slug'],
                category=item['category'],
                author='Zuhraan Team',
                excerpt=item['excerpt'],
                content=sanitize_content(item['content']),
                seo_title=item['seo_title'],
                seo_description=item['seo_description'],
                focus_keyword=item['focus_keyword'],
                tags=item['tags'],
                takeaway=item['takeaway'],
                status='draft',
            )
            db.session.add(post)
            created += 1
        db.session.commit()
        print(f'Seeded {created} draft blog posts (skipped {skipped} existing).')


if __name__ == '__main__':
    seed_drafts()
