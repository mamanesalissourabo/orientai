import { Search } from 'lucide-react';

export function SearchInput({ value, onChange, placeholder, label }: { value: string; onChange: (value: string) => void; placeholder: string; label: string }) {
  return (
    <div className="position-relative flex-grow-1">
      <Search size={16} className="position-absolute top-50 translate-middle-y ms-4 text-gray-500" />
      <input
        type="search"
        className="form-control form-control-solid ps-12"
        placeholder={placeholder}
        aria-label={label}
        value={value}
        maxLength={100}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
