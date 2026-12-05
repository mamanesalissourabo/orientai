import { useState } from 'react';

import { useAuth, useCurrentUser } from '@/features/auth/AuthProvider';
import { api, unwrap } from '@/shared/api/client';
import { useToast } from '@/shared/ui/Toasts';

/** Choix de recevoir (ou non) les notifications par e-mail. */
export function EmailPreference() {
  const user = useCurrentUser();
  const { updateUser } = useAuth();
  const notify = useToast();
  const [saving, setSaving] = useState(false);

  const toggle = async (enabled: boolean) => {
    setSaving(true);
    try {
      updateUser(await unwrap(api.PATCH('/api/v1/users/me/preferences', { body: { email_notifications: enabled } })));
      notify('success', enabled ? 'Tu recevras les notifications par e-mail.' : 'Plus de notifications par e-mail.');
    } catch {
      notify('error', 'Enregistrement impossible pour le moment.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="mb-10" aria-labelledby="section-emails">
      <h2 id="section-emails" className="fs-4 fw-bold text-gray-900 mb-3">Notifications par e-mail</h2>
      <label className="form-check form-switch form-check-custom form-check-solid align-items-start gap-3">
        <input
          className="form-check-input flex-shrink-0"
          type="checkbox"
          checked={user.email_notifications}
          disabled={saving}
          onChange={(e) => toggle(e.target.checked)}
        />
        <span className="d-flex flex-column">
          <span className="fs-6 fw-semibold text-gray-900">Recevoir un e-mail à {user.email}</span>
          <span className="fs-7 text-gray-600">
            Rappels d'échéance et demandes d'accès, regroupés. Ce que tu as déjà lu dans l'application n'est pas renvoyé.
          </span>
        </span>
      </label>
    </section>
  );
}
