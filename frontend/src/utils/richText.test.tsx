import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/react';
import { RichText } from './richText';

describe('RichText', () => {
  it('renders bold, inline code and headings', () => {
    const { container } = render(<RichText text={'# 小结\n这是 **关键** 信号，看 `δ 2.1` 处'} />);
    expect([...container.querySelectorAll('strong')].map((e) => e.textContent)).toContain('关键');
    expect(container.querySelector('code')?.textContent).toBe('δ 2.1');
    expect(container.textContent).toContain('小结');
    expect(container.textContent).not.toContain('**');
    expect(container.textContent).not.toContain('#');
  });

  it('never interprets HTML', () => {
    const { container } = render(<RichText text={'<img src=x onerror=alert(1)> **<b>x</b>**'} />);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('b')).toBeNull();
    expect(container.textContent).toContain('<img src=x onerror=alert(1)>');
  });

  it('leaves SMILES digits alone (no chemical subscripts)', () => {
    const { container } = render(<RichText text={'`CC(=O)OC1=CC=CC=C1`'} />);
    expect(container.querySelector('code')?.textContent).toBe('CC(=O)OC1=CC=CC=C1');
    expect(container.querySelector('sub')).toBeNull();
  });
});
