// Seed a few real people per company with Deepline's free people search.
// Output stays local (local/ is gitignored). Read only: search, no enrichment.
import deepline from 'deepline';

export default async function (input: { domains: string[]; per_company?: number }) {
  const perCompany = input.per_company ?? 5;
  const people: Array<Record<string, string>> = [];
  for (const domain of input.domains) {
    const result = await deepline.tools.execute({
      id: 'find_people',
      tool: 'search_contact',
      input: { domain, page_size: perCompany, free_only: true },
      description: 'Find a few current employees at the company (free people search).',
      staleAfterSeconds: 86400,
    });
    for (const row of result.rows('people').slice(0, perCompany)) {
      const f = row.fields;
      people.push({
        first_name: String(f.first_name?.value ?? ''),
        last_name: String(f.last_name?.value ?? ''),
        title: String(f.title?.value ?? ''),
        domain,
        linkedin: String((row.response as { linkedin_url?: string; linkedin?: string })?.linkedin_url
          ?? (row.response as { linkedin?: string })?.linkedin ?? ''),
      });
    }
  }
  return { people };
}
