import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react';
import { api, errorText, topics, todayInZone } from './api';
import type { Profile } from './types';

export function Dialog({
  title,
  children,
  onClose,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const heading = useId();
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    const dialog = ref.current;
    dialog?.showModal();
    return () => {
      dialog?.close();
      if (opener?.isConnected) opener.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      className="calendar-dialog"
      aria-labelledby={heading}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          const rect = event.currentTarget.getBoundingClientRect();
          if (
            event.clientX < rect.left ||
            event.clientX > rect.right ||
            event.clientY < rect.top ||
            event.clientY > rect.bottom
          )
            onClose();
        }
      }}
    >
      <header>
        <div>
          <span className="calendar-eyebrow">ВАШЕ ПРОСТРАНСТВО</span>
          <h2 id={heading}>{title}</h2>
        </div>
        <button
          type="button"
          className="calendar-icon-button"
          aria-label="Закрыть диалог"
          onClick={onClose}
        >
          ×
        </button>
      </header>
      {children}
    </dialog>
  );
}

export function ProfileDialog({
  profile,
  onSaved,
  onClose,
}: {
  profile: Profile;
  onSaved: (profile: Profile) => void;
  onClose: () => void;
}) {
  const [name, setName] = useState(profile.name);
  const [birth, setBirth] = useState(profile.birth_date ?? '');
  const [timezone, setTimezone] = useState(profile.timezone);
  const [interests, setInterests] = useState(profile.interests);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const timezones = Array.from(
    new Set([profile.timezone, ...Intl.supportedValuesOf('timeZone')]),
  ).sort();
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      onSaved(
        await api<Profile>('/profile', 'PUT', {
          name,
          birth_date: birth,
          timezone,
          interests,
        }),
      );
    } catch (error) {
      setError(errorText(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={
        profile.birth_date ? 'Настроить свой день' : 'Давайте познакомимся'
      }
      onClose={onClose}
    >
      <p className="calendar-dialog-intro">
        Имя — для приветствия, дата рождения — для возраста и знака, интересы —
        для вашей ленты. Профиль сохранится в этом браузере без регистрации.
      </p>
      <form onSubmit={submit} className="calendar-form">
        <label>
          Как к вам обращаться
          <input
            name="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            maxLength={60}
            autoComplete="given-name"
            placeholder="Ваше имя"
          />
        </label>
        <div className="calendar-form-row">
          <label>
            Дата рождения
            <input
              type="date"
              name="birth_date"
              value={birth}
              onChange={(e) => setBirth(e.target.value)}
              required
              min="1900-01-01"
              max={todayInZone(timezone)}
              autoComplete="bday"
            />
          </label>
          <label>
            Часовой пояс
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
            >
              {timezones.map((value) => (
                <option key={value} value={value}>
                  {value.replaceAll('_', ' ')}
                </option>
              ))}
            </select>
          </label>
        </div>
        <fieldset>
          <legend>
            Что вам интересно? <small>Выберите хотя бы одну тему</small>
          </legend>
          <div className="calendar-interest-options">
            {Object.entries(topics).map(([id, label]) => (
              <button
                key={id}
                type="button"
                aria-pressed={interests.includes(id)}
                onClick={() =>
                  setInterests((items) =>
                    items.includes(id)
                      ? items.filter((item) => item !== id)
                      : [...items, id],
                  )
                }
              >
                {label}
                <span aria-hidden="true">
                  {interests.includes(id) ? '✓' : '+'}
                </span>
              </button>
            ))}
          </div>
        </fieldset>
        {error && (
          <p className="calendar-error" role="alert">
            {error}
          </p>
        )}
        <button
          className="calendar-button"
          type="submit"
          disabled={busy || !interests.length}
        >
          {busy ? 'Сохраняем…' : 'Сохранить мой профиль'}{' '}
          <span aria-hidden="true">↗</span>
        </button>
        <p className="calendar-fineprint">
          Данные хранятся на сервере и доступны по cookie этого браузера. После
          её удаления восстановить профиль без аккаунта не получится.
        </p>
      </form>
    </Dialog>
  );
}

export function HabitDialog({
  initial = '',
  onSave,
  onClose,
}: {
  initial?: string;
  onSave: (title: string) => Promise<void>;
  onClose: () => void;
}) {
  const [title, setTitle] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await onSave(title);
      onClose();
    } catch (error) {
      setError(errorText(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={initial ? 'Переименовать привычку' : 'Начать с малого'}
      onClose={onClose}
    >
      <p className="calendar-dialog-intro">
        Одна небольшая ежедневная привычка. Отметки доступны начиная с дня её
        создания.
      </p>
      <form className="calendar-form" onSubmit={submit}>
        <label>
          Название привычки
          <input
            name="habit"
            required
            maxLength={80}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Например, читать 15 минут"
          />
        </label>
        {error && (
          <p className="calendar-error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="calendar-button" disabled={busy}>
          {busy
            ? 'Сохраняем…'
            : initial
              ? 'Сохранить название'
              : 'Добавить привычку'}{' '}
          <span aria-hidden="true">+</span>
        </button>
      </form>
    </Dialog>
  );
}

export function ConfirmDialog({
  title,
  description,
  button,
  onConfirm,
  onClose,
}: {
  title: string;
  description: string;
  button: string;
  onConfirm: () => Promise<void>;
  onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  return (
    <Dialog title={title} onClose={onClose}>
      <p className="calendar-dialog-intro">{description}</p>
      {error && (
        <p className="calendar-error" role="alert">
          {error}
        </p>
      )}
      <div className="calendar-dialog-actions">
        <button
          className="calendar-button calendar-button-secondary"
          disabled={busy}
          onClick={onClose}
        >
          Отмена
        </button>
        <button
          className="calendar-button"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            try {
              await onConfirm();
              onClose();
            } catch (error) {
              setError(errorText(error));
            } finally {
              setBusy(false);
            }
          }}
        >
          {busy ? 'Сохраняем…' : button}
        </button>
      </div>
    </Dialog>
  );
}
