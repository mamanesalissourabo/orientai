import { Check, Eye, Mail, ShieldCheck, X } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { ApiError } from '@/shared/api/client';
import { formatDay } from '@/shared/format';
import { ConfirmDialog } from '@/shared/ui/Modal';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { Spinner } from '@/shared/ui/Spinner';
import { useToast } from '@/shared/ui/Toasts';

import {
  useChildren, useDecide, useParents, useRequestAccess, useWithdraw,
  type LinkForParent, type LinkForStudent, type LinkStatus, type StudentDecision,
} from './api';

const STATUS: Record<LinkStatus, { label: string; badge: string }> = {
  en_attente: { label: 'En attente', badge: 'badge-light-warning' },
  acceptee: { label: 'Accès accordé', badge: 'badge-light-success' },
  refusee: { label: 'Refusée', badge: 'badge-light-danger' },
  revoquee: { label: 'Accès fermé', badge: 'badge-light' },
};

const StatusBadge = ({ status }: { status: LinkStatus }) => <span className={`badge fs-8 ${STATUS[status].badge}`}>{STATUS[status].label}</span>;

const errorText = (error: unknown) => (error instanceof ApiError ? error.message : 'Action impossible pour le moment.');

// --- Parent -------------------------------------------------------------------

function RequestForm() {
  const request = useRequestAccess();
  const notify = useToast();
  const [email, setEmail] = useState('');
  const [ack, setAck] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    try {
      const result = await request.mutateAsync(email.trim());
      setAck(result.message);
      setEmail('');
    } catch (error) {
      notify('error', errorText(error));
    }
  };

  return (
    <form onSubmit={submit} className="mb-10">
      <label className="form-label fw-semibold" htmlFor="student_email">E-mail du compte OrientAI de ton enfant</label>
      <div className="d-flex flex-column flex-sm-row gap-3">
        <input id="student_email" type="email" required className="form-control form-control-solid" placeholder="prenom.nom@exemple.com" autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />
        <button type="submit" className="btn kt-ai-gradient text-white fw-bold flex-shrink-0" disabled={request.isPending || !email.trim()}>
          {request.isPending ? <Spinner /> : 'Demander l’accès'}
        </button>
      </div>
      <div className="form-text">Ton enfant reçoit la demande dans son espace et décide de l'accepter ou non. Il peut retirer l'accès à tout moment.</div>
      {ack && <div className="alert bg-light-primary border-0 text-gray-800 mt-4 mb-0">{ack}</div>}
    </form>
  );
}

function ChildRow({ link }: { link: LinkForParent }) {
  const withdraw = useWithdraw();
  const request = useRequestAccess();
  const notify = useToast();
  const [confirm, setConfirm] = useState(false);
  const active = link.status === 'en_attente' || link.status === 'acceptee';

  const doWithdraw = async () => {
    setConfirm(false);
    try {
      await withdraw.mutateAsync(link.id);
    } catch (error) {
      notify('error', errorText(error));
    }
  };
  const resend = async () => {
    try {
      await request.mutateAsync(link.requested_email);
      notify('success', 'Demande renvoyée.');
    } catch (error) {
      notify('error', errorText(error));
    }
  };

  const when =
    link.status === 'acceptee' && link.responded_at ? `Accepté le ${formatDay(link.responded_at)}`
      : link.status === 'refusee' && link.responded_at ? `Refusée le ${formatDay(link.responded_at)}`
        : link.status === 'revoquee' && link.revoked_at ? `Fermé le ${formatDay(link.revoked_at)}`
          : `Demandé le ${formatDay(link.requested_at)}`;

  return (
    <div className="kt-opp-card d-flex flex-column flex-md-row align-items-md-center gap-3">
      <div className="flex-grow-1 min-w-0">
        <div className="d-flex flex-wrap align-items-center gap-2 mb-1">
          <span className="fs-5 fw-bold text-gray-900 text-truncate">{link.student_name ?? link.requested_email}</span>
          <StatusBadge status={link.status} />
        </div>
        <div className="text-gray-600 fs-7">
          {link.student_name && <>{link.requested_email} · </>}
          {when}
        </div>
      </div>
      <div className="d-flex flex-wrap gap-2">
        {link.status === 'acceptee' && link.student_id && (
          <Link to={`/famille/${link.student_id}`} className="btn btn-sm btn-light-primary">
            <Eye size={16} /> Voir son profil
          </Link>
        )}
        {active && (
          <button type="button" className="btn btn-sm btn-light" onClick={() => setConfirm(true)} disabled={withdraw.isPending}>
            {link.status === 'acceptee' ? 'Renoncer à l’accès' : 'Retirer la demande'}
          </button>
        )}
        {!active && (
          <button type="button" className="btn btn-sm btn-light" onClick={resend} disabled={request.isPending}>
            <Mail size={16} /> Renvoyer la demande
          </button>
        )}
      </div>
      <ConfirmDialog
        open={confirm}
        message={link.status === 'acceptee' ? 'Renoncer à l’accès au profil ? Il faudra une nouvelle demande pour le retrouver.' : 'Retirer cette demande ?'}
        confirmLabel="Confirmer"
        onConfirm={doWithdraw}
        onCancel={() => setConfirm(false)}
      />
    </div>
  );
}

function ParentSpace() {
  const children = useChildren();
  return (
    <>
      <RequestForm />
      <h2 className="fs-4 fw-bold text-gray-900 mb-4">Mes demandes</h2>
      {children.isPending && <Loading />}
      {children.isError && <LoadError />}
      {children.data?.length === 0 && <div className="text-gray-600">Aucune demande pour l'instant.</div>}
      <div className="d-flex flex-column gap-3">
        {children.data?.map((link) => <ChildRow key={link.id} link={link} />)}
      </div>
      <div className="text-gray-600 fs-7 mt-6">
        Une demande reste « en attente » tant que ton enfant n'y a pas répondu, ou si aucun compte bachelier n'utilise cet e-mail.
      </div>
    </>
  );
}

// --- Bachelier ------------------------------------------------------------------

const DECISIONS: Record<StudentDecision, string> = {
  accept: 'Accès accordé.',
  refuse: 'Demande refusée.',
  revoke: 'Accès retiré.',
};

function ParentRow({ link }: { link: LinkForStudent }) {
  const decide = useDecide();
  const notify = useToast();
  const [confirmRevoke, setConfirmRevoke] = useState(false);

  const act = async (decision: StudentDecision) => {
    setConfirmRevoke(false);
    try {
      await decide.mutateAsync({ linkId: link.id, decision });
      notify('success', DECISIONS[decision]);
    } catch (error) {
      notify('error', errorText(error));
    }
  };

  return (
    <div className={`kt-opp-card d-flex flex-column flex-md-row align-items-md-center gap-3 ${link.status === 'en_attente' ? 'border-warning' : ''}`}>
      <div className="flex-grow-1 min-w-0">
        <div className="d-flex flex-wrap align-items-center gap-2 mb-1">
          <span className="fs-5 fw-bold text-gray-900">{link.parent_name}</span>
          <StatusBadge status={link.status} />
        </div>
        <div className="text-gray-600 fs-7">{link.parent_email} · demandé le {formatDay(link.requested_at)}</div>
      </div>
      <div className="d-flex flex-wrap gap-2">
        {link.status === 'en_attente' && (
          <>
            <button type="button" className="btn btn-sm btn-light-success" onClick={() => act('accept')} disabled={decide.isPending}>
              <Check size={16} /> Accepter
            </button>
            <button type="button" className="btn btn-sm btn-light-danger" onClick={() => act('refuse')} disabled={decide.isPending}>
              <X size={16} /> Refuser
            </button>
          </>
        )}
        {link.status === 'acceptee' && (
          <button type="button" className="btn btn-sm btn-light-danger" onClick={() => setConfirmRevoke(true)} disabled={decide.isPending}>
            Retirer l'accès
          </button>
        )}
      </div>
      <ConfirmDialog
        open={confirmRevoke}
        message={`Retirer à ${link.parent_name} l'accès à ton profil ? Il ne pourra plus le consulter.`}
        confirmLabel="Retirer l'accès"
        onConfirm={() => act('revoke')}
        onCancel={() => setConfirmRevoke(false)}
      />
    </div>
  );
}

function StudentAccess() {
  const parents = useParents();
  return (
    <>
      <div className="d-flex gap-3 rounded bg-light-primary p-5 mb-8">
        <ShieldCheck size={22} className="text-primary flex-shrink-0" />
        <div className="text-gray-800 fs-6">
          Un parent autorisé voit <strong>ton profil</strong> (série, notes, goûts, projet). Il ne voit <strong>ni tes conversations</strong> avec l'assistant, ni tes notes personnelles. Tu peux retirer l'accès à tout moment.
        </div>
      </div>
      {parents.isPending && <Loading />}
      {parents.isError && <LoadError />}
      {parents.data?.length === 0 && (
        <div className="text-gray-600">Aucune demande. Un parent peut en faire une depuis son compte OrientAI avec ton adresse e-mail.</div>
      )}
      <div className="d-flex flex-column gap-3">
        {parents.data?.map((link) => <ParentRow key={link.id} link={link} />)}
      </div>
    </>
  );
}

export function FamilyPage() {
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  return isStudent ? (
    <PageShell title="Accès de mes parents" subtitle="Tu décides qui peut suivre ton orientation.">
      <StudentAccess />
    </PageShell>
  ) : (
    <PageShell title="Suivre mon enfant" subtitle="Consulte le profil d'orientation de ton enfant, avec son accord.">
      <ParentSpace />
    </PageShell>
  );
}
