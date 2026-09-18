export const samples = [
  {
    id: 'membrane',
    name: 'Water & membranes',
    passage: 'During osmosis, water crosses a membrane that lets water through but blocks dissolved particles.\nIf pressure is equal on both sides, net water movement is toward the side with more dissolved particles.\nAs water enters that side, the pressure there can increase.\nThis pressure can oppose further net movement.',
    goal: 'Explain the direction of net water movement and how pressure can oppose it.',
    known_concepts: 'cells, membranes, dissolved particles',
  },
  {
    id: 'familiar',
    name: 'A familiar idea',
    passage: 'A plant needs water and sunlight to grow. Its roots take in water from the soil. Its leaves collect sunlight.',
    goal: 'Explain how a plant gets what it needs to grow.',
    known_concepts: 'plants, roots, leaves, water, sunlight, soil',
  },
  {
    id: 'conditions',
    name: 'Nested conditions',
    passage: 'If a number is divisible by four, it is a leap year, unless it is divisible by one hundred, in which case it is only a leap year if it is also divisible by four hundred.',
    goal: 'Decide whether a given year is a leap year.',
    known_concepts: 'whole numbers, division, remainders',
  },
];

export const initialForm = { ...samples[0], presentation: 'visible', reading_grade: 6, capacity: 4 };

export function applySample(current, id) {
  const sample = samples.find(item => item.id === id);
  return sample ? { ...current, ...sample, sampleId: id } : current;
}

export function updateFormValue(current, field, value) {
  const next = { ...current, [field]: value };
  if (field === 'passage') {
    const sample = samples.find(item => item.id === current.sampleId);
    if (sample) {
      if (current.goal === sample.goal) next.goal = '';
      if (current.known_concepts === sample.known_concepts) next.known_concepts = '';
    }
    next.sampleId = null;
  }
  return next;
}
