import { useLayoutEffect, useRef, type ReactNode } from 'react';

interface Props {
  label: string;
  children: ReactNode;
  onDismiss?: () => void;
  wide?: boolean;
}

/** Mounted only while open. The browser traps focus and makes the page underneath inert. */
export function StudyDialog({ label, children, onDismiss, wide }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    if (dialog.showModal) dialog.showModal();
    else dialog.open = true;
    dialog.querySelector('input')?.focus();
    return () => dialog.close?.();
  }, []);

  return (
    <dialog ref={ref} className={`cr-dialog cr-panel ${wide ? 'max-w-4xl' : 'max-w-md'}`}
      aria-label={label} aria-modal="true"
      onKeyDown={event => event.stopPropagation()}
      onCancel={event => {
        // A newly issued recovery code must stay visible until explicitly acknowledged.
        event.preventDefault();
        onDismiss?.();
      }}>
      {children}
    </dialog>
  );
}
