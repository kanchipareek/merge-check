// Check which emails are still deliverable. Read only: no email is sent.
// Output columns: email, status (valid / invalid / catch_all / unknown ...).
import deepline from 'deepline';

export default async function (input: { emails: string[] }) {
  const rows = await deepline
    .dataset('emails', input.emails.map((email) => ({ email })))
    .withColumn('_check', async (row) =>
      deepline.runPlay('email_validation', 'prebuilt/email-validation', { email: row.email }, {
        description: 'Check whether the email address is still deliverable.',
      }),
    )
    .withColumn('status', (row) => String((row._check as { validation_status?: string })?.validation_status ?? 'unknown'))
    .run({ key: 'email', columnOrder: ['email', 'status'] });
  return { rows };
}
