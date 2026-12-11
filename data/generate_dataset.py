"""
data/generate_dataset.py
─────────────────────────────────────────────────────────────────
Generates a robust 2,400+ balanced dataset of tech and product reviews
in data/reviews.csv.

Covers:
  1. Standard e-commerce tech reviews (phones, laptops, earbuds, etc.)
  2. Indian Tanglish / informal expressions ('sema', 'super ah irukku',
     'waste da', 'romba nalla irukku', 'worth for money', 'battery backup',
     'paisa vasool', 'vera level', 'tharu maru', 'veena pochu', etc.)
  3. Common typos & phonetic spelling ('awsm', 'wrost', 'battrry', 'disapointed')
  4. Missing space phrases ('worthformoney', 'wasteofmoney', 'batterybackup')

Usage:
  python data/generate_dataset.py
"""
import os
import random
import csv

OUTPUT_CSV = os.path.join(os.path.dirname(__file__), "reviews.csv")

random.seed(42)

PRODUCTS = [
    "phone", "smartphone", "mobile", "laptop", "earbuds", "headphones",
    "smartwatch", "device", "tablet", "charger", "powerbank", "Bluetooth speaker",
    "gaming laptop", "TWS earbuds", "camera", "monitor", "fitness band",
    "wireless mouse", "mechanical keyboard", "fast charger", "neckband", "smart TV"
]

BRANDS = [
    "Apple", "Samsung", "Sony", "Dell", "OnePlus", "Xiaomi", "Boat", "Lenovo",
    "HP", "Asus", "Realme", "Noise", "Nothing", "Motorola", "JBL", "Anker"
]

POS_OPENERS = [
    "Hands down", "Honestly,", "To be frank,", "After 2 weeks of use,", "Bought this recently,",
    "My honest review:", "Got this in Diwali sale,", "Review after 1 month:", "Just received today,",
    "Totally impressed,", "Guys,", "Bro,", "Hey everyone,", "I must say,", "Unbelievable,",
    "No doubts at all,", "Genuinely speaking,", "Must buy product,", "Five stars without a doubt,"
]

NEG_OPENERS = [
    "Extremely disappointed,", "Waste of time and money,", "Terrible experience,",
    "Beware before buying,", "Regret buying this,", "Do not buy this,", "Warning to all buyers,",
    "Worst experience,", "Horrible,", "Frustrated with this purchase,", "After 3 days,",
    "Big mistake buying this,", "Fraud product,", "Zero stars if possible,", "Please stay away,"
]

NEU_OPENERS = [
    "Decent enough,", "Average product,", "Fair experience,", "Honest take:",
    "It is okay,", "Overall,", "For the price,", "Normal usage review:", "Nothing special,",
    "My balanced opinion:", "Daily driver review:", "Passable device,", "It does the job,"
]

POS_COMPONENTS = [
    ("battery backup is phenomenal", "easily lasts 2 full days without charging"),
    ("camera quality is superb", "takes crisp, vibrant, and stunning photos even in low light"),
    ("display is breathtaking", "120Hz refresh rate makes every animation buttery smooth"),
    ("build quality feels ultra-premium", "sturdy metal frame with sleek finish"),
    ("processing speed is lightning fast", "handles heavy multi-tasking and gaming without any stutter"),
    ("sound clarity is mindblowing", "deep punchy bass and crystal clear vocals"),
    ("fast charging is super convenient", "0 to 100 percent in just 35 minutes"),
    ("ergonomics are fantastic", "lightweight, comfortable in hands, and looks stylish"),
    ("connectivity is rock solid", "instant pairing and zero latency on Bluetooth"),
    ("value for money proposition is unmatched", "delivers flagship features at budget price")
]

NEG_COMPONENTS = [
    ("battery backup is horrible", "drains from 100 to 10 percent within 3 hours"),
    ("camera quality is terribly blurry", "full of noise, washed out colors, and awful night shots"),
    ("display started flickering", "green vertical lines appeared across the screen in 4 days"),
    ("overheating is a severe hazard", "gets burning hot like an iron box during basic calls"),
    ("performance is shockingly laggy", "apps crash continuously and touchscreen freezes"),
    ("sound output is pathetic", "tinny volume with painful crackling distortion at high volume"),
    ("charging port became loose", "stopped charging completely after one week"),
    ("build quality is cheap flimsy plastic", "creaks upon slight pressure and scratched immediately"),
    ("microphone is completely muffled", "people cannot hear my voice on regular phone calls"),
    ("customer service was utterly unhelpful", "refused warranty replacement for a dead unit")
]

NEU_COMPONENTS = [
    ("battery backup is average", "lasts about a workday under moderate usage"),
    ("camera is acceptable for social media", "good in daylight but struggles in dark settings"),
    ("display is fine", "bright enough indoors though reflections are noticeable outdoors"),
    ("performance is satisfactory", "fine for browsing and video streaming, but slows down in heavy games"),
    ("sound is okay", "clear dialogue but lacking in bass punch"),
    ("build is plastic but decent", "not premium feeling but feels durable enough for daily use"),
    ("charging speed is standard", "takes around 90 minutes for a complete charge"),
    ("features are reasonable", "covers all the basics expected in this segment")
]

# Indian Tanglish & Informal templates
TANGLISH_POS = [
    "Sema {product}! Battery backup vera level ah irukku da.",
    "Super ah irukku intha {product}. Highly recommend panren.",
    "Romba nalla irukku bro. Worth for money device.",
    "Vera level {product}! Camera quality tharu maru mass.",
    "Battery backup semaya irukku, 2 days tharalama varuthu.",
    "Display vera level da! Watching movies is pure joy on this {product}.",
    "Mass product! Intha price ku ithu vida nalla {product} kedaikathu.",
    "Worth varma worth! Sound blast ah irukku.",
    "Supera work aaguthu. Delivery um romba fast ah vanthuchu.",
    "Nalla product pa. Battery backup sema, lag konjam kooda illa.",
    "Paisa vasool! Best {product} in this budget range, sema quality.",
    "Tharu maru performance. Gaming la heating issue perusa illa.",
    "Semma sound quality and bass vera level ah irukku.",
    "Romba smooth ah irukku display refresh rate. Totally worth for money.",
    "Ekdum mast {product}! Packing super and works flawlessly.",
    "Pakka mass {product}. Enakku romba pudichirukku.",
    "Camera mass ah irukku, night mode photos tharu maru.",
    "Worthu worthu! Full day charge nalla nikkuthu.",
    "Design and finish super ah irukku, feels like flagship {product}.",
    "Speed super da! Apps open aaga time edukkala, sema fast.",
    "Romba satisfied with this {product}. Family full ah use pandrom.",
    "Mic clarity and sound blast ah irukku during calls, super da.",
    "Fast delivery and sema packing. Product vera level quality.",
    "Worth for money bro! Indha budget la it is a jackpot.",
    "Battery backup sema da, continuous gaming panna kooda heat aagala.",
    "Super ah irukku sound output, bass tharu maru level.",
    "Sema phone da! Display vera level brightness and vibrant colors.",
    "Romba nalla irukku build quality, solid metal feel in hand.",
    "Paisa vasool {product}! Full day battery backup super ah irukku.",
    "Vera level speed bro, multitasking la lag eh illa, sema!"
]

TANGLISH_NEG = [
    "Waste da! Intha {product} vaangatheenga, kaasu waste.",
    "Romba worst ah irukku. 2 days la battery dead aayiduchu.",
    "Thalaivali product da ithu. Always lagging and freezing.",
    "Veena pochu! Display la green lines vanthuruchu within one week.",
    "Sothappal {product}. Sound romba low ah irukku, useless da.",
    "Battery backup romba mosam da, charge nikka maatenguthu.",
    "Bakwaas {product}! Ekdum bekar quality and worst customer service.",
    "Kachra product! Waste of money, don't buy da friends.",
    "Camera worstu! Photos full ah blurry ah irukku, waste piece.",
    "Heating problem romba athigam da, phone kai la vaikka mudiyala.",
    "Mosam ah irukku build quality, cheap plastic mari irukku.",
    "Kaasu waste! Service centre la response illa, fraud da.",
    "Charge potta 4 hours aaguthu, aana 1 hour la charge theenthuduthu.",
    "Speaker odanji pochu within 10 days. Sothappal sound quality.",
    "Romba worst experience da. Return request kooda accept pannala.",
    "Display udanjiduchu light ah keela vizhunthathukke. Poor durability.",
    "Battery drain romba fast ah irukku. Waste of time and money.",
    "Lag aagi thalaivali varuthu. Calling la mic kooda kekala da.",
    "Ghatiya product! Flipkart / Amazon la duplicate anupitanga.",
    "Nikka maatenguthu charge. Worst battery backup ever seen.",
    "Periya fraud da. Description la sonnathu edhum vela seiyala.",
    "Romba mosama irukku intha brand. Inime vaangave maaten.",
    "Sound romba weak da, outdoors la ringtone kooda kekala.",
    "Touch response mosama irukku, ghost touch problem irukku.",
    "Waste piece! Don't waste your hard earned money da.",
    "Sothappal build quality da. Buttons ellam loose aagi pochu.",
    "Thalaivali experience, Amazon delivery damaged item kudhuthutanga.",
    "Romba worst battery backup, 2 hours kooda thaangala.",
    "Veena pochu kaasu. Speaker crackling sound varuthu.",
    "Don't buy da! Total waste piece, zero star rating."
]

TANGLISH_NEU = [
    "Average ah irukku intha {product}. Nothing extraordinary.",
    "Intha price ku paravala da. Basic use ku chalega.",
    "Sumar ah irukku. Camera average, but battery ok ok.",
    "Theek thaak {product}. Romba perusa onnum illa, but normal ah work aaguthu.",
    "Paravala da, budget friendly option. Expectation romba vekkathinga.",
    "Ok ok product. Daily office work ku passable ah irukku.",
    "Kam chalau device. Price point ku reasonable performance.",
    "Sumara irukku sound quality. Heavy bass expect pannatheenga.",
    "Perusa onnum illa da, normal {product} mari thaan irukku.",
    "Intha budget ku okayish. Neither super nor waste, just average.",
    "Decent ah irukku. Battery backup 1 day varuthu, chalega.",
    "Sumar quality. Casual browsing ku suitable, heavy gaming ku set aagathu.",
    "Normal ah work aaguthu bro. Delivery correct time ku vanthuchu.",
    "Sumarana {product}. Basic expectations satisfy pannuthu.",
    "Paravaala da, for basic calling and WhatsApp it is fine.",
    "Theek thaak experience. Sound volume could have been louder.",
    "Average build quality. Gets the job done for office work.",
    "Just okay ah irukku. Nothing great, nothing terrible.",
    "Price ku thagunda mari average performance, paravala.",
    "Normal battery backup and okay display clarity. Chalega."
]

# Typo and missing space variations
TYPO_POS = [
    "Awsome {product}! battrry backup is very gud and camra is super.",
    "Osm {product}! Totally worth the mony. Disply is very bright.",
    "Vry gud quality. recvd in gud condition, battery lasts 2 days.",
    "Lov this {product}! exclnt sound and supr fast charging.",
    "Great experiance, fast dilivery and very satisfyd with perfomance.",
    "Supr {product}! Highli recomended to all my frends.",
    "Battrry backup is awsm, no heting issue at all.",
    "Bestest {product} ever! camra clarity is outstanding.",
    "Fantastik {product}, solid qualiti and vry fast charging.",
    "Exellent build and awsum sound clarity. Lov it!",
    "No lag, blazeing fast speed. Supr happy with this phon.",
    "Realy good {product}! Worth every rupes spent.",
    "Pefect {product} for daily use. Batery lasts full day.",
    "Weldone {brand}! This {product} is absolutly fantastik.",
    "Superb quallity and awsm packing. Fast chargr included."
]

TYPO_NEG = [
    "Wrost {product} ever! battrry dead within 3 hours. Disapointed.",
    "Terible quallity, heats like iron box. Horrible experiance.",
    "Totaly disapointed with this phon. Camra quality is so bad.",
    "Defective peice received. Screen is borken inside.",
    "Worstt customer service. Dilivery was late and item damaged.",
    "Pathetik sound and mic not working. Usless {product}.",
    "Dissapointment! Overheats quikly and hangs all the time.",
    "Horible build. Buttons stoped working after one week.",
    "Battrry drains so fast. Crapy {product}, avoid at all cost.",
    "Disapointing perfomance. Laggy and slow display response.",
    "Rubish quality. Chargr stopped working in 4 days.",
    "Wrost purchase! Plz dont buy this phon, totaly fake.",
    "Screen has dead pixls and touch is not responsiv.",
    "Beter not to buy. Very bad experence with brand.",
    "Hephone mic is completely borken. Waste of mony."
]

TYPO_NEU = [
    "Decent {product}. Camra is averge but battrry is okay.",
    "Phon is ok ok. Nothin special for this mony.",
    "Normel perfomance. Does basic tasks fine.",
    "Average quallity. Dilivery on time, packagin decent.",
    "It is an averge {product}. Accepteble for basic use.",
    "Priced ok, qualiti is moderate. Just okay experince.",
    "Passable {product}. Batery is okayish.",
    "Standard {product}. Workin fine so far."
]

MISSING_SPACE_POS = [
    "This is completely worthformoney! Super fast delivery and great quality.",
    "Amazing batterybackup on this {product}, easily lasts 48 hours.",
    "Bestproduct in this price segment, totally valueformoney.",
    "Verygood soundquality and solid buildquality. Five stars!",
    "Fastdelivery by seller and superbproduct. Very happy with purchase.",
    "No heatingissue, excellent displayquality and great batterybackup.",
    "Totally worthit! The cameraquality is awesome.",
    "Goodquality materials used, verygood experience so far.",
    "Valueformoney gadget! Bestproduct I bought this year.",
    "Superbproduct with excellent batterybackup and fastdelivery."
]

MISSING_SPACE_NEG = [
    "Complete wasteofmoney! The {product} died within two weeks.",
    "Worstproduct I ever bought, terrible customer support.",
    "Severe heatingissue and abnormal batterydrain. Do not buy!",
    "Poorquality plastic and notworking right out of the box.",
    "Verybad product, donotbuy this from online.",
    "Heavy batteryissue, charge drains in 2 hours.",
    "Notworth the price tag. Defective screenquality.",
    "Soundquality is pathetic and mic is notworking properly.",
    "Heatingproblem is dangerous. Terriblequality components.",
    "Worstproduct with horrible customer service. Total wasteofmoney."
]

MISSING_SPACE_NEU = [
    "It is an okproduct. Does the basic job well enough.",
    "Averagephone for students. Nothing extraordinary.",
    "Moderate batterybackup and normalquality speakers.",
    "Valueformoney is moderate. Acceptableperformance.",
    "Decentproduct overall. Decent batterybackup for regular use."
]


def generate_dataset():
    unique_reviews = set()
    records = []

    # ── 1. Positive Reviews (Target: ~850) ─────────────────────────────────────
    pos_count = 0
    # Combinatorial generation
    while pos_count < 850:
        roll = random.random()
        product = random.choice(PRODUCTS)
        brand = random.choice(BRANDS)

        if roll < 0.35:
            # Opener + Components
            opener = random.choice(POS_OPENERS)
            c1, d1 = random.choice(POS_COMPONENTS)
            c2, d2 = random.choice(POS_COMPONENTS)
            while c1 == c2:
                c2, d2 = random.choice(POS_COMPONENTS)
            tail = random.choice([
                f"Overall, {brand} did a commendable job on this {product}.",
                f"Five stars for this awesome {product}!",
                f"Definitely recommend buying this {product}.",
                "Super happy with the purchase!"
            ])
            text = f"{opener} the {c1} because {d1}. Also, {c2}. {tail}"
        elif roll < 0.65:
            # Tanglish
            t = random.choice(TANGLISH_POS).format(product=product, brand=brand)
            extra = random.choice([
                "Romba happy!", "Worth for money pa.", "Super delivery by seller.",
                "Mass performance!", "Vera level experience bro.", "Sema quality!"
            ])
            text = f"{t} {extra}" if random.random() < 0.5 else t
        elif roll < 0.85:
            # Typos
            t = random.choice(TYPO_POS).format(product=product, brand=brand)
            text = t
        else:
            # Missing space
            t = random.choice(MISSING_SPACE_POS).format(product=product, brand=brand)
            text = t

        if text not in unique_reviews:
            unique_reviews.add(text)
            records.append((text, "positive"))
            pos_count += 1

    # ── 2. Negative Reviews (Target: ~850) ─────────────────────────────────────
    neg_count = 0
    while neg_count < 850:
        roll = random.random()
        product = random.choice(PRODUCTS)
        brand = random.choice(BRANDS)

        if roll < 0.35:
            # Opener + Components
            opener = random.choice(NEG_OPENERS)
            c1, d1 = random.choice(NEG_COMPONENTS)
            c2, d2 = random.choice(NEG_COMPONENTS)
            while c1 == c2:
                c2, d2 = random.choice(NEG_COMPONENTS)
            tail = random.choice([
                f"Do not waste your money on this {brand} {product}.",
                "Zero stars, applying for refund immediately.",
                "Worst purchase I have ever made.",
                "Complete failure of a product."
            ])
            text = f"{opener} the {c1} as it {d1}. Moreover, {c2}. {tail}"
        elif roll < 0.65:
            # Tanglish
            t = random.choice(TANGLISH_NEG).format(product=product, brand=brand)
            extra = random.choice([
                "Kaasu pochu da.", "Waste of money totally.", "Worst customer support.",
                "Plz don't buy da.", "Thalaivali product.", "Veena pochu!"
            ])
            text = f"{t} {extra}" if random.random() < 0.5 else t
        elif roll < 0.85:
            # Typos
            t = random.choice(TYPO_NEG).format(product=product, brand=brand)
            text = t
        else:
            # Missing space
            t = random.choice(MISSING_SPACE_NEG).format(product=product, brand=brand)
            text = t

        if text not in unique_reviews:
            unique_reviews.add(text)
            records.append((text, "negative"))
            neg_count += 1

    # ── 3. Neutral Reviews (Target: ~750) ──────────────────────────────────────
    neu_count = 0
    while neu_count < 750:
        roll = random.random()
        product = random.choice(PRODUCTS)
        brand = random.choice(BRANDS)

        if roll < 0.40:
            # Opener + Components
            opener = random.choice(NEU_OPENERS)
            c1, d1 = random.choice(NEU_COMPONENTS)
            tail = random.choice([
                f"It is an average {product} for casual users.",
                "Neither impressed nor disappointed.",
                "Fair deal for the money spent.",
                "Satisfies basic expectations."
            ])
            text = f"{opener} the {c1} because {d1}. {tail}"
        elif roll < 0.75:
            # Tanglish
            t = random.choice(TANGLISH_NEU).format(product=product, brand=brand)
            text = t
        elif roll < 0.90:
            # Typos
            t = random.choice(TYPO_NEU).format(product=product, brand=brand)
            text = t
        else:
            # Missing space
            t = random.choice(MISSING_SPACE_NEU).format(product=product, brand=brand)
            text = t

        if text not in unique_reviews:
            unique_reviews.add(text)
            records.append((text, "neutral"))
            neu_count += 1

    random.shuffle(records)
    return records


def main():
    print("[INFO] Generating robust 2,400+ balanced review dataset...")
    records = generate_dataset()
    total = len(records)
    pos = sum(1 for _, l in records if l == "positive")
    neg = sum(1 for _, l in records if l == "negative")
    neu = sum(1 for _, l in records if l == "neutral")

    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
    with open(OUTPUT_CSV, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "label"])
        for text, label in records:
            writer.writerow([text, label])

    print(f"[SUCCESS] Successfully wrote {total} reviews to {OUTPUT_CSV}")
    print(f"  - Positive: {pos}")
    print(f"  - Negative: {neg}")
    print(f"  - Neutral:  {neu}")


if __name__ == "__main__":
    main()
