export const needsNewAnalysis = field => field !== 'capacity';

export function buildAnalysisPayload(form) {
  const readingGrade = form.reading_grade ?? 6;
  if (!Number.isInteger(readingGrade) || readingGrade < 1 || readingGrade > 12) throw new RangeError('Choose a reading grade from 1 through 12.');
  return {
    passage: form.passage,
    goal: form.goal,
    known_concepts: form.known_concepts,
    presentation: form.presentation,
    reading_grade: readingGrade,
    capacity: form.capacity,
  };
}
