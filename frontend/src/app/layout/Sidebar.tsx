import { LogOut, MessageSquare, Moon, Sparkles, Sun, Trash2, X } from 'lucide-react';
import { useRef, useState } from 'react';
import { Link, NavLink, useNavigate, useParams } from 'react-router';

import { useAuth, useCurrentUser } from '@/features/auth/AuthProvider';
import { useConversations, useDeleteConversation } from '@/features/chat/api';
import { ApiError } from '@/shared/api/client';
import { useTheme } from '@/shared/hooks/useTheme';
import { BrandLogo, InitialsAvatar } from '@/shared/ui/Avatar';
import { Dropdown } from '@/shared/ui/Dropdown';
import { ConfirmDialog } from '@/shared/ui/Modal';
import { useToast } from '@/shared/ui/Toasts';

const ROLE_LABELS: Record<string, string> = { bachelier: 'Bachelier', parent: 'Parent', admin: 'Administrateur' };

function ConversationHistory({ onNavigate }: { onNavigate: () => void }) {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const notify = useToast();
  const conversations = useConversations();
  const remove = useDeleteConversation();
  const [toDelete, setToDelete] = useState<string | null>(null);

  const confirmDelete = async () => {
    const id = toDelete;
    setToDelete(null);
    if (!id) return;
    try {
      await remove.mutateAsync(id);
      if (id === conversationId) navigate('/chat');
      notify('success', 'Conversation supprimée.');
    } catch (error) {
      notify('error', error instanceof ApiError ? error.message : 'Suppression impossible.');
    }
  };

  return (
    <>
      <div className="kt-ai-section-title mt-0">Conversations</div>
      <div className="d-flex flex-column" id="kt_ai_history">
        {conversations.isPending && <div className="text-muted fs-7 px-3 py-2">Chargement…</div>}
        {conversations.isError && <div className="text-danger fs-7 px-3 py-2">Historique indisponible.</div>}
        {conversations.data?.length === 0 && <div className="text-muted fs-7 px-3 py-2">Aucune conversation pour le moment.</div>}
        {conversations.data?.map((c) => (
          <div key={c.id} className={`kt-ai-history-item kt-ai-history-row ${c.id === conversationId ? 'active' : ''}`}>
            <Link to={`/chat/${c.id}`} className="d-flex align-items-center gap-3 flex-grow-1 min-w-0 text-reset" onClick={onNavigate}>
              <MessageSquare size={18} strokeWidth={1.8} className="flex-shrink-0 text-gray-500" />
              <span className="text-truncate">{c.title}</span>
            </Link>
            <button type="button" className="btn btn-icon btn-sm w-25px h-25px kt-ai-history-delete" title="Supprimer la conversation" onClick={() => setToDelete(c.id)}>
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
      <ConfirmDialog
        open={toDelete !== null}
        message="Supprimer cette conversation ? Cette action est définitive."
        confirmLabel="Supprimer"
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      />
    </>
  );
}

function UserFooter() {
  const user = useCurrentUser();
  const { logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const [open, setOpen] = useState(false);
  const anchorRef = useRef<HTMLDivElement>(null);
  const role = user.roles.map((r) => ROLE_LABELS[r] ?? r).join(' · ');

  return (
    <div className="card-footer border-0 pt-0 pb-3 px-5">
      <div
        ref={anchorRef}
        role="button"
        tabIndex={0}
        aria-haspopup="menu"
        aria-expanded={open}
        className="d-flex align-items-center rounded px-3 py-2 cursor-pointer bg-hover-light"
        onClick={() => setOpen((v) => !v)}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && setOpen((v) => !v)}
      >
        <InitialsAvatar name={user.full_name} size={40} className="me-3" />
        <div className="d-flex flex-column min-w-0">
          <span className="fs-6 fw-bold text-gray-900 text-truncate">{user.full_name}</span>
          <span className="fs-7 text-muted">{role}</span>
        </div>
      </div>
      <Dropdown open={open} onClose={() => setOpen(false)} anchorRef={anchorRef} placement="top-start" className="menu-gray-800 fw-semibold fs-5 py-3 kt-ai-menu kt-ai-user-menu">
        <div className="menu-item px-3">
          <div className="menu-content px-3 py-2 fs-7 text-muted fw-normal text-truncate">{user.email}</div>
        </div>
        <div className="separator" />
        <div className="menu-item px-3">
          <button type="button" className="menu-link px-3 w-100 border-0 bg-transparent text-start" onClick={() => { setOpen(false); toggleTheme(); }}>
            <span className="kt-ai-menu-icon">{isDark ? <Sun size={18} strokeWidth={1.8} /> : <Moon size={18} strokeWidth={1.8} />}</span>
            <span className="menu-title">{isDark ? 'Mode clair' : 'Mode sombre'}</span>
          </button>
        </div>
        <div className="separator" />
        <div className="menu-item px-3">
          <button type="button" className="menu-link px-3 w-100 border-0 bg-transparent text-start" onClick={() => { setOpen(false); void logout(); }}>
            <span className="kt-ai-menu-icon"><LogOut size={18} strokeWidth={1.8} /></span>
            <span className="menu-title">Se déconnecter</span>
          </button>
        </div>
      </Dropdown>
    </div>
  );
}

/** Barre latérale : sur mobile, panneau ouvert par le bouton menu de l'en-tête. */
export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <aside className={`flex-column flex-lg-row-auto w-100 w-lg-300px kt-sidebar ${open ? 'kt-sidebar-open' : ''}`} id="kt_ai_aside" aria-label="Navigation">
      <div className="card card-flush kt-ai-card h-100">
        <div className="card-header pt-5 border-0 flex-nowrap kt-ai-aside-head">
          <Link to="/chat" className="card-title d-flex align-items-center" onClick={onClose}>
            <BrandLogo size={40} />
            <span className="fs-3 fw-bold text-gray-900 ms-3">OrientAI</span>
          </Link>
          <div className="card-toolbar d-lg-none">
            <button type="button" className="btn btn-sm btn-icon btn-active-light-primary" onClick={onClose} aria-label="Fermer le menu">
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="card-body pt-2">
          <NavLink to="/chat" end className="btn kt-ai-gradient text-white d-flex flex-stack px-6 py-2 fw-bold fs-4 kt-ai-newchat" onClick={onClose}>
            Nouvelle conversation
            <Sparkles size={22} strokeWidth={1.8} />
          </NavLink>
          <ConversationHistory onNavigate={onClose} />
        </div>

        <UserFooter />
      </div>
    </aside>
  );
}
