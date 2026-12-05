import { Building2, History, HeartHandshake, LogOut, MessageSquare, Moon, PanelLeft, PanelRight, ShieldCheck, Sparkles, Sun, Trash2, Trophy, UserRound, X } from 'lucide-react';
import { useRef, useState, type RefObject } from 'react';
import { Link, NavLink, useNavigate, useParams } from 'react-router';

import { useAuth, useCurrentUser } from '@/features/auth/AuthProvider';
import { useConversations, useDeleteConversation } from '@/features/chat/api';
import { useParents } from '@/features/family/api';
import { NotificationBell, NotificationsNavItem } from '@/features/notifications/NotificationBell';
import { useStudentProfile } from '@/features/profile/api';
import { ApiError } from '@/shared/api/client';
import { useTheme } from '@/shared/hooks/useTheme';
import { BrandLogo, InitialsAvatar } from '@/shared/ui/Avatar';
import { Dropdown, type Placement } from '@/shared/ui/Dropdown';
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

/** Liens vers les espaces de l'application (hors conversations). */
function MainNav({ onNavigate }: { onNavigate: () => void }) {
  return (
    <nav className="d-flex flex-column mb-6" aria-label="Espaces">
      <NotificationsNavItem onNavigate={onNavigate} />
      <NavLink to="/bourses" className={({ isActive }) => `kt-ai-history-item mb-1 ${isActive ? 'active' : ''}`} onClick={onNavigate}>
        <Trophy size={18} strokeWidth={1.8} />
        <span className="flex-grow-1 fw-semibold">Bourses & concours</span>
      </NavLink>
      <NavLink to="/catalogue" className={({ isActive }) => `kt-ai-history-item mb-1 ${isActive ? 'active' : ''}`} onClick={onNavigate}>
        <Building2 size={18} strokeWidth={1.8} />
        <span className="flex-grow-1 fw-semibold">Établissements</span>
      </NavLink>
      <FamilyLink onNavigate={onNavigate} />
      <ProfileLink onNavigate={onNavigate} />
      <AdminLink onNavigate={onNavigate} />
    </nav>
  );
}

/** Espace famille : « Mon enfant » pour un parent, accès parents (et demandes à traiter) pour un bachelier. */
function FamilyLink({ onNavigate }: { onNavigate: () => void }) {
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  const parents = useParents(isStudent);
  const pending = parents.data?.filter((l) => l.status === 'en_attente').length ?? 0;
  if (!isStudent && !user.roles.includes('parent')) return null;

  return (
    <NavLink to="/famille" className={({ isActive }) => `kt-ai-history-item mb-1 ${isActive ? 'active' : ''}`} onClick={onNavigate}>
      <HeartHandshake size={18} strokeWidth={1.8} />
      <span className="flex-grow-1 fw-semibold">{isStudent ? 'Accès parents' : 'Mon enfant'}</span>
      {pending > 0 && (
        <span className="badge badge-warning" title="Demandes en attente">{pending}</span>
      )}
    </NavLink>
  );
}

/** Lien vers le profil ; pour un bachelier, rappelle ce qu'il reste à compléter. */
function ProfileLink({ onNavigate }: { onNavigate: () => void }) {
  const user = useCurrentUser();
  const profile = useStudentProfile(user.roles.includes('bachelier'));
  const completion = profile.data?.completion;

  return (
    <NavLink to="/profil" className={({ isActive }) => `kt-ai-history-item mb-1 ${isActive ? 'active' : ''}`} onClick={onNavigate}>
      <UserRound size={18} strokeWidth={1.8} />
      <span className="flex-grow-1 fw-semibold">Mon profil</span>
      {completion !== undefined && completion < 100 && (
        <span className="badge badge-light-primary" title="Profil complété">{completion} %</span>
      )}
    </NavLink>
  );
}

/** Back-office : visible des seuls administrateurs. */
function AdminLink({ onNavigate }: { onNavigate: () => void }) {
  const user = useCurrentUser();
  if (!user.roles.includes('admin')) return null;
  return (
    <NavLink to="/admin" className={({ isActive }) => `kt-ai-history-item mb-1 ${isActive ? 'active' : ''}`} onClick={onNavigate}>
      <ShieldCheck size={18} strokeWidth={1.8} />
      <span className="flex-grow-1 fw-semibold">Back-office</span>
    </NavLink>
  );
}

/** Menu du compte (thème, déconnexion) : ouvert depuis le pied de la barre ou le rail. */
function UserMenu({ open, onClose, anchorRef, placement }: { open: boolean; onClose: () => void; anchorRef: RefObject<HTMLElement | null>; placement: Placement }) {
  const user = useCurrentUser();
  const { logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  return (
    <Dropdown open={open} onClose={onClose} anchorRef={anchorRef} placement={placement} offset={[0, 10]} className="menu-gray-800 fw-semibold fs-5 py-3 kt-ai-menu kt-ai-user-menu">
      <div className="menu-item px-3">
        <div className="menu-content px-3 py-2 fs-7 text-muted fw-normal text-truncate">{user.email}</div>
      </div>
      <div className="separator" />
      <div className="menu-item px-3">
        <button type="button" className="menu-link px-3 w-100 border-0 bg-transparent text-start" onClick={() => { onClose(); toggleTheme(); }}>
          <span className="kt-ai-menu-icon">{isDark ? <Sun size={18} strokeWidth={1.8} /> : <Moon size={18} strokeWidth={1.8} />}</span>
          <span className="menu-title">{isDark ? 'Mode clair' : 'Mode sombre'}</span>
        </button>
      </div>
      <div className="separator" />
      <div className="menu-item px-3">
        <button type="button" className="menu-link px-3 w-100 border-0 bg-transparent text-start" onClick={() => { onClose(); void logout(); }}>
          <span className="kt-ai-menu-icon"><LogOut size={18} strokeWidth={1.8} /></span>
          <span className="menu-title">Se déconnecter</span>
        </button>
      </div>
    </Dropdown>
  );
}

function UserFooter() {
  const user = useCurrentUser();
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
      <UserMenu open={open} onClose={() => setOpen(false)} anchorRef={anchorRef} placement="top-start" />
    </div>
  );
}

type SidebarProps = {
  /** Mobile : panneau coulissant ouvert. */
  open: boolean;
  onClose: () => void;
  /** Bureau : barre repliée en rail d'icônes. */
  collapsed: boolean;
  onCollapse: () => void;
};

/** Barre latérale : repliable sur ordinateur, panneau coulissant sur mobile. */
export function Sidebar({ open, onClose, collapsed, onCollapse }: SidebarProps) {
  return (
    <aside
      className={`flex-column flex-lg-row-auto w-100 w-lg-300px kt-sidebar ${open ? 'kt-sidebar-open' : ''} ${collapsed ? 'kt-sidebar-collapsed' : ''}`}
      id="kt_ai_aside"
      aria-label="Navigation"
    >
      <div className="card card-flush kt-ai-card h-100">
        <div className="card-header pt-5 border-0 flex-nowrap kt-ai-aside-head">
          <Link to="/chat" className="card-title d-flex align-items-center" onClick={onClose}>
            <BrandLogo size={40} />
            <span className="fs-3 fw-bold text-gray-900 ms-3">OrientAI</span>
          </Link>
          <div className="card-toolbar">
            <button type="button" className="btn btn-sm btn-icon btn-active-light-primary text-gray-600 d-none d-lg-inline-flex" title="Masquer le menu" aria-label="Masquer le menu" onClick={onCollapse}>
              <PanelLeft size={20} strokeWidth={1.8} />
            </button>
            <button type="button" className="btn btn-sm btn-icon btn-active-light-primary d-lg-none" onClick={onClose} aria-label="Fermer le menu">
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="card-body pt-2">
          <NavLink to="/chat" end className="btn kt-ai-gradient text-white d-flex flex-stack px-6 py-2 fw-bold fs-4 kt-ai-newchat" onClick={onClose}>
            Nouvelle conversation
            <Sparkles size={22} strokeWidth={1.8} />
          </NavLink>
          <MainNav onNavigate={onClose} />
          <ConversationHistory onNavigate={onClose} />
        </div>

        <UserFooter />
      </div>
    </aside>
  );
}

/** Barre repliée (ordinateur) : rail d'icônes, comme dans le modèle AI Assistant. */
export function Rail({ onExpand }: { onExpand: () => void }) {
  const user = useCurrentUser();
  const [menuOpen, setMenuOpen] = useState(false);
  const avatarRef = useRef<HTMLButtonElement>(null);
  const iconBtn = 'btn btn-icon btn-active-light-primary text-gray-700 kt-ai-rail-btn';

  return (
    <nav className="kt-ai-rail card kt-ai-card d-none d-lg-flex" id="kt_ai_rail" aria-label="Navigation (menu replié)">
      <div className="d-flex flex-column align-items-center flex-grow-1 py-5 gap-2">
        <button type="button" className={iconBtn} title="Afficher le menu" aria-label="Afficher le menu" onClick={onExpand}>
          <PanelRight size={20} strokeWidth={1.8} />
        </button>
        <Link to="/chat" className="btn btn-icon kt-ai-gradient text-white rounded-circle kt-ai-rail-new my-6" title="Nouvelle conversation" aria-label="Nouvelle conversation">
          <Sparkles size={20} strokeWidth={1.8} />
        </Link>
        <button type="button" className={iconBtn} title="Conversations" aria-label="Afficher les conversations" onClick={onExpand}>
          <History size={20} strokeWidth={1.8} />
        </button>
        <NotificationBell className={iconBtn} />
        <NavLink to="/bourses" className={iconBtn} title="Bourses & concours" aria-label="Bourses & concours">
          <Trophy size={20} strokeWidth={1.8} />
        </NavLink>
        <NavLink to="/catalogue" className={iconBtn} title="Établissements & formations" aria-label="Établissements & formations">
          <Building2 size={20} strokeWidth={1.8} />
        </NavLink>
        <NavLink to="/famille" className={iconBtn} title="Famille" aria-label="Famille">
          <HeartHandshake size={20} strokeWidth={1.8} />
        </NavLink>
        <NavLink to="/profil" className={iconBtn} title="Mon profil" aria-label="Mon profil">
          <UserRound size={20} strokeWidth={1.8} />
        </NavLink>
        {user.roles.includes('admin') && (
          <NavLink to="/admin" className={iconBtn} title="Back-office" aria-label="Back-office">
            <ShieldCheck size={20} strokeWidth={1.8} />
          </NavLink>
        )}

        <div className="mt-auto">
          <button
            ref={avatarRef}
            type="button"
            className="btn p-0 border-0 bg-transparent"
            title={user.full_name}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((v) => !v)}
          >
            <InitialsAvatar name={user.full_name} size={40} />
          </button>
          <UserMenu open={menuOpen} onClose={() => setMenuOpen(false)} anchorRef={avatarRef} placement="right-end" />
        </div>
      </div>
    </nav>
  );
}
