import { ConditionExplanation } from '../types';

export const CONDITION_EXPLANATIONS: Record<string, ConditionExplanation> = {
  acne: {
    detected_concern: 'Acne (Pimples & Clogged Pores)',
    what_it_means:
      'Small bumps, blackheads, whiteheads, or inflamed red pimples on your skin. They develop when natural skin oils and dead skin cells block your pores.',
    common_signs: [
      'Red, tender bumps or whiteheads on the cheeks, forehead, or chin',
      'Small clogged pores or blackheads in oilier areas',
      'Localized redness and mild soreness around active breakouts',
    ],
    possible_causes: [
      'Extra oil production mixed with trapped dead skin cells',
      'Natural skin bacteria multiplying inside clogged pores',
      'Hormonal changes, stress, or heavy pore-clogging products',
    ],
    basic_skincare_tips: [
      'Wash your face gently twice a day with a mild, soap-free cleanser.',
      'Use gentle ingredients like Salicylic Acid (BHA) or Niacinamide to keep pores clear.',
      'Never pick, squeeze, or pop pimples to prevent scarring and dark marks.',
      'Choose lightweight, oil-free, non-comedogenic moisturizers and sunscreen.',
    ],
    when_to_see_doctor: [
      'If you develop deep, painful cysts or nodules under the skin.',
      'If breakouts do not improve after 6 to 8 weeks of consistent gentle skincare.',
      'If blemishes leave deep marks, scars, or persistent dark patches.',
    ],
  },
  eczema: {
    detected_concern: 'Eczema (Dry, Sensitive & Irritated Skin)',
    what_it_means:
      'A common skin condition that makes patches of skin dry, red, itchy, and sensitive. It happens when the skin\'s protective moisture barrier is weakened and loses water easily.',
    common_signs: [
      'Dry, rough, or flaky patches of skin',
      'Red or brownish irritation that feels itchy or tight',
      'Heightened sensitivity to dry weather or scented products',
    ],
    possible_causes: [
      'A weakened skin moisture barrier that loses water quickly',
      'Exposure to dry air, hot water, harsh soaps, or synthetic fragrances',
      'Genetic sensitivity or exposure to dust and common irritants',
    ],
    basic_skincare_tips: [
      'Apply a rich, fragrance-free moisturizer within 3 minutes of washing to lock in water.',
      'Use lukewarm water instead of hot showers, which can strip natural oils.',
      'Avoid products containing alcohol, artificial perfumes, and harsh physical scrubs.',
      'Look for soothing barrier ingredients like Ceramides and Colloidal Oatmeal.',
    ],
    when_to_see_doctor: [
      'If itching is intense and disrupts your sleep or daily routine.',
      'If the skin cracks, oozes fluid, or shows signs of a bacterial infection.',
      'If regular gentle moisturizers do not bring noticeable relief within two weeks.',
    ],
  },
  pigmentation: {
    detected_concern: 'Hyperpigmentation (Dark Spots & Uneven Tone)',
    what_it_means:
      'Dark patches or spots on your skin caused by extra pigment production. They may appear due to sun exposure, acne marks, or hormonal changes.',
    common_signs: [
      'Flat brown, tan, or dark spots on sun-exposed areas',
      'Dark marks left behind after pimples or bug bites heal',
      'Symmetrical darker patches across the forehead or cheeks',
    ],
    possible_causes: [
      'Sun exposure triggering the skin to produce extra melanin pigment',
      'Healing marks left after acne breakouts or skin irritation',
      'Hormonal fluctuations from pregnancy, birth control, or stress',
    ],
    basic_skincare_tips: [
      'Apply broad-spectrum SPF 50+ sunscreen every single morning, rain or shine.',
      'Use gentle brightening ingredients like Vitamin C, Niacinamide, or Azelaic Acid.',
      'Avoid harsh aggressive scrubbing, which can irritate the skin and darken marks.',
      'Keep skin well-hydrated to support healthy natural cellular turnover.',
    ],
    when_to_see_doctor: [
      'If any dark spot changes in size, shape, color, or has irregular jagged borders.',
      'If dark patches spread rapidly or itch and bleed.',
      'If you want professional treatments like prescription creams or clinical peels.',
    ],
  },
  fungal: {
    detected_concern: 'Fungal Skin Infection (Ringworm / Yeast Pattern)',
    what_it_means:
      'A superficial skin condition caused by microscopic yeast or fungi that grow in warm, moist areas of the skin. It often causes circular, itchy, or scaly patches.',
    common_signs: [
      'Itchy circular or oval patches with slightly raised edges',
      'Fine surface scaling or peeling around the edges of the patch',
      'Clusters of tiny, uniform, itchy bumps in sweat-prone areas',
    ],
    possible_causes: [
      'Moisture and sweat trapped against the skin during hot or humid weather',
      'Wearing tight, non-breathable synthetic clothing or athletic gear',
      'Using heavy occlusive oils that feed natural skin yeast',
    ],
    basic_skincare_tips: [
      'Keep the affected area clean, dry, and well-ventilated.',
      'Change out of sweaty clothes promptly after exercise.',
      'Avoid sharing towels, pillows, or personal clothing with others.',
      'Avoid applying heavy plant oils, butter, or steroid creams without advice.',
    ],
    when_to_see_doctor: [
      'To confirm the condition with a simple clinical test if you are unsure.',
      'If the rash spreads, feels intensely itchy, or doesn\'t improve with over-the-counter care.',
      'If the rash is near your eyes, scalp, or fingernails.',
    ],
  },
  psoriasis: {
    detected_concern: 'Psoriasis (Thick & Scaly Skin Patches)',
    what_it_means:
      'A skin condition where new skin cells grow faster than normal, building up into thick, red patches often topped with silvery flakes. It is related to how the immune system behaves.',
    common_signs: [
      'Raised red patches with clear, sharp borders',
      'Silvery or white flakes that easily shed from the surface',
      'Dry, cracked skin that may feel tender or occasionally itchy',
    ],
    possible_causes: [
      'An overactive immune response speeding up skin cell turnover',
      'Family history or genetics',
      'Triggers such as cold dry weather, skin injury, stress, or infections',
    ],
    basic_skincare_tips: [
      'Apply thick, fragrance-free creams or ointments right after bathing to soften scales.',
      'Take short, lukewarm baths and gently pat your skin dry.',
      'Do not peel or pick at dry flakes, as this can irritate the skin further.',
      'Use gentle soothing moisturizers containing ingredients like Urea or Colloidal Oat.',
    ],
    when_to_see_doctor: [
      'To get an accurate clinical diagnosis and specialized prescription treatment.',
      'If patches cover large areas of skin, crack, or cause significant discomfort.',
      'If skin symptoms are accompanied by joint stiffness or swelling.',
    ],
  },
  rosacea: {
    detected_concern: 'Rosacea (Facial Redness & Flushing)',
    what_it_means:
      'A common sensitive skin condition that causes persistent redness, flushing, and visible tiny blood vessels, usually on the cheeks, nose, and forehead.',
    common_signs: [
      'Frequent blushing, flushing, or persistent redness on the central face',
      'Small visible red blood vessels across the cheeks or nose',
      'Sensitive skin that stings or burns easily when applying products',
      'Small red bumps that look like pimples but do not have blackheads',
    ],
    possible_causes: [
      'Sensitive facial blood vessels that dilate easily',
      'Triggers like hot drinks, spicy foods, alcohol, and sudden weather changes',
      'Sun exposure, strong winds, and emotional stress',
    ],
    basic_skincare_tips: [
      'Identify and avoid your individual triggers (e.g., spicy meals, intense heat).',
      'Use very gentle, fragrance-free skincare made specifically for reactive skin.',
      'Wear mineral sunscreen (zinc oxide or titanium dioxide) every day to protect against UV heat.',
      'Avoid harsh scrubs, alcohol toners, and hot water on your face.',
    ],
    when_to_see_doctor: [
      'If facial redness is persistent, uncomfortable, or worsening.',
      'If your eyes feel gritty, dry, or irritated (ocular rosacea).',
      'For prescription creams (like Azelaic Acid or Ivermectin) that effectively calm redness.',
    ],
  },
  healthy: {
    detected_concern: 'Healthy & Balanced Skin',
    what_it_means:
      'Your skin is in a balanced, healthy state! The natural protective barrier is working well, keeping moisture inside and irritants out.',
    common_signs: [
      'Smooth texture with a natural healthy glow',
      'Even skin tone without prominent redness or discoloration',
      'Comfortable feeling throughout the day (neither too dry nor too oily)',
    ],
    possible_causes: [
      'Consistent gentle skincare habits',
      'Good daily hydration and sun protection',
      'A resilient, well-maintained skin moisture barrier',
    ],
    basic_skincare_tips: [
      'Keep up your daily basics: gentle cleansing, lightweight hydration, and daily SPF 50+.',
      'Stay well-hydrated throughout the day and eat a balanced, colorful diet.',
      'Avoid over-cleansing or introducing too many strong active ingredients at the same time.',
      'Clean your pillowcases regularly and wash away sunscreen before going to bed.',
    ],
    when_to_see_doctor: [
      'For routine yearly skin wellness checkups.',
      'If you ever notice an unusual spot or changing mole.',
    ],
  },
  dryness: {
    detected_concern: 'Dryness & Dehydration',
    what_it_means:
      'Your skin is lacking water and essential surface moisture. It may feel tight or rough, especially after washing or in air-conditioned environments.',
    common_signs: [
      'Tight, uncomfortable feeling after washing',
      'Fine dry lines or rough patches on the cheeks',
      'Lack of natural bounce and healthy radiance',
    ],
    possible_causes: [
      'Low humidity, air conditioning, or cold dry weather',
      'Over-washing with harsh, foaming soaps',
      'Not drinking enough water throughout the day',
    ],
    basic_skincare_tips: [
      'Apply a hydrating serum with Hyaluronic Acid or Glycerin on damp skin.',
      'Lock in hydration with a soothing ceramide moisturizer.',
      'Avoid hot water and use a humidifier if you are indoors with dry air.',
    ],
    when_to_see_doctor: [
      'If skin cracks, bleeds, or becomes red and painful.',
      'If intense dryness does not improve with rich daily moisturizing.',
    ],
  },
  other: {
    detected_concern: 'Unable to identify the skin concern accurately',
    what_it_means:
      'The AI system could not confidently identify a specific skin condition from this photo. This can happen with complex or mixed skin patterns, unusual lighting, or conditions outside our trained categories.',
    common_signs: [
      'The photo may have shadows, reflections, or soft focus',
      'The skin features do not strongly match a single clear condition',
      'Multiple overlapping skin factors may be present',
    ],
    possible_causes: [
      'Lighting, blur, or camera angle limiting visual clarity',
      'Complex or overlapping skin characteristics',
      'A condition that requires an in-person clinical examination',
    ],
    basic_skincare_tips: [
      'Retake the photo in bright, indirect natural daylight facing a window.',
      'Stick to simple basics: a gentle cleanser and a mild, fragrance-free moisturizer.',
      'Do not apply strong medicated creams or acids before getting professional guidance.',
    ],
    when_to_see_doctor: [
      'Because AI analysis is inconclusive, consulting a qualified dermatologist is the safest and best choice.',
      'Seek immediate medical attention if you experience severe pain, spreading redness, bleeding, or open sores.',
    ],
  },
};

export function getConditionExplanation(conditionId?: string): ConditionExplanation {
  if (!conditionId) return CONDITION_EXPLANATIONS.other;
  const key = conditionId.toLowerCase();
  return (
    CONDITION_EXPLANATIONS[key] ||
    CONDITION_EXPLANATIONS.other
  );
}

