import { describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { GuidedTour, type TourStep } from './GuidedTour';

function Page({ showDiag }: { showDiag: boolean }) {
  return (
    <div>
      <nav data-tour="nav" style={{ width: 100, height: 20 }}>导航</nav>
      {showDiag && <div data-tour="diagnostic">诊断</div>}
    </div>
  );
}

// jsdom has no layout: give elements a box so they count as visible.
function withLayout() {
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({
    x: 10, y: 10, top: 10, left: 10, right: 110, bottom: 30, width: 100, height: 20, toJSON: () => ({}),
  } as DOMRect);
  vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue([{}] as unknown as DOMRectList);
}

const steps = (before = vi.fn()): TourStep[] => [
  { title: '欢迎', body: '第一步', before },
  { title: '导航栏', body: '看这里', targets: ['nav'] },
  { title: '诊断', body: '可选', targets: ['diagnostic'], optional: true },
  { title: '结束', body: '完成' },
];

describe('GuidedTour', () => {
  it('walks forward, back, and finishes', async () => {
    vi.useFakeTimers();
    withLayout();
    const before = vi.fn();
    const onClose = vi.fn();
    render(
      <>
        <Page showDiag />
        <GuidedTour steps={steps(before)} open onClose={onClose} />
      </>
    );
    expect(screen.getByRole('heading', { name: '欢迎' })).toBeInTheDocument();
    expect(before).toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: /下一步/ }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
    });
    expect(screen.getByRole('heading', { name: '导航栏' })).toBeInTheDocument();
    expect(document.querySelector('.cr-spot')).not.toBeNull(); // spotlight on the target
    fireEvent.click(screen.getByRole('button', { name: /上一步/ }));
    expect(screen.getByRole('heading', { name: '欢迎' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
    });
    expect(screen.getByRole('heading', { name: '诊断' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    expect(screen.getByRole('button', { name: '开始学习' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '开始学习' }));
    expect(onClose).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });

  it('skips an optional step whose target never appears', async () => {
    vi.useFakeTimers();
    withLayout();
    render(
      <>
        <Page showDiag={false} />
        <GuidedTour steps={steps()} open onClose={() => {}} />
      </>
    );
    fireEvent.keyDown(window, { key: 'ArrowRight' }); // -> 导航栏
    await act(async () => {
      await vi.advanceTimersByTimeAsync(300);
    });
    fireEvent.keyDown(window, { key: 'ArrowRight' }); // -> 诊断 (missing)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(screen.getByRole('heading', { name: '结束' })).toBeInTheDocument();
    vi.useRealTimers();
  });

  it('keeps keyboard focus in the tour and lets Enter activate the focused button', () => {
    const onClose = vi.fn();
    render(<GuidedTour steps={steps()} open onClose={onClose} />);
    const close = screen.getByRole('button', { name: '跳过引导' });
    const next = screen.getByRole('button', { name: '下一步' });
    close.focus();
    expect(fireEvent.keyDown(close, { key: 'Enter' })).toBe(true);
    expect(screen.getByRole('heading', { name: '欢迎' })).toBeInTheDocument();
    fireEvent.keyDown(close, { key: 'Tab', shiftKey: true });
    expect(next).toHaveFocus();
    fireEvent.keyDown(next, { key: 'Tab' });
    expect(close).toHaveFocus();
    fireEvent.click(close);
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('Escape closes it', () => {
    const onClose = vi.fn();
    render(<GuidedTour steps={steps()} open onClose={onClose} />);
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalled();
  });
});
