import React from 'react';
import { BookOpen, X } from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
}

export const NmrCheatSheetModal: React.FC<Props> = ({ open, onClose }) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-4xl max-h-[85vh] overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl">
        <div className="sticky top-0 flex items-center justify-between border-b border-slate-800 bg-slate-900/95 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-cyan-400" />
            <h3 className="text-sm font-bold text-white">¹H NMR 实验室速查手册 & 核心微课</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-6 text-xs">
          {/* 1. Chemical Shift Table */}
          <section className="space-y-2">
            <h4 className="font-semibold text-cyan-300">一、常见化学位移 δ (ppm) 特征区间</h4>
            <div className="overflow-x-auto rounded-xl border border-slate-800">
              <table className="w-full text-left">
                <thead className="bg-slate-950 text-slate-400">
                  <tr>
                    <th className="px-3 py-2">δ 区间 (ppm)</th>
                    <th className="px-3 py-2">质子类型 / 官能团</th>
                    <th className="px-3 py-2">典型示例与判别要点</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 text-slate-200">
                  <tr>
                    <td className="px-3 py-2 font-mono text-sky-300">0.8 – 1.8</td>
                    <td className="px-3 py-2">饱和烷烃 R-CH3, R-CH2-R</td>
                    <td className="px-3 py-2 text-slate-400">叔丁基 -C(CH3)3 常为 9H 尖锐单峰 (~1.2 ppm)</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-mono text-amber-300">2.0 – 3.2</td>
                    <td className="px-3 py-2">羰基 α-氢 / 苄位 / 末端炔氢 -C≡C-H</td>
                    <td className="px-3 py-2 text-slate-400">丙酮 2.17；末端炔氢因三键磁各向异性屏蔽区反常出现在 1.8–3.2 ppm</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-mono text-emerald-300">3.2 – 4.5</td>
                    <td className="px-3 py-2">连氧/卤素 α-氢 (-OCH3, -OCH2-, -CH2Br)</td>
                    <td className="px-3 py-2 text-slate-400">醚 ~3.2–3.5；酯 -OCH3 ~3.7–3.9；酯 -OCH2- ~4.1–4.4；芳胺 -NH2 宽峰遇 D₂O 消失</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-mono text-pink-300">4.8 – 7.5</td>
                    <td className="px-3 py-2">烯烃氢 (C=C-H)</td>
                    <td className="px-3 py-2 text-slate-400">反式 ³J_trans = 12–18 Hz；顺式 ³J_cis = 6–12 Hz；偕偶合 ²J_gem ≈ 1–3 Hz</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-mono text-purple-300">6.5 – 8.8</td>
                    <td className="px-3 py-2">芳香环 / 杂芳环氢 (Ar-H)</td>
                    <td className="px-3 py-2 text-slate-400">吸电子基(-NO2, -C=O)邻位 7.8–8.2；给电子基(-NH2, -OCH3)邻位 6.6–7.0；吡啶 α-H 8.5 (J≈5.8 Hz)</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-mono text-rose-300">9.5 – 13.0</td>
                    <td className="px-3 py-2">醛基 (-CHO) / 螯合酚羟基 / 羧酸 (-COOH)</td>
                    <td className="px-3 py-2 text-slate-400">醛基 9.5–10.2（不与 D₂O 交换）；羧酸 10.5–13.0（宽峰，D₂O 交换消失）；螯合酚 -OH 10.5–12.0</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          {/* 2. n+1 Rule & Classic Fragments */}
          <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-2">
              <h4 className="font-semibold text-amber-300">二、峰裂分 n+1 规则（核心易错点）</h4>
              <p className="text-slate-300 leading-relaxed">
                一级谱中，若一组氢只与另一组 <strong className="text-white">n 个彼此等价的氢以相同的 J 偶合</strong>，信号就裂分为 n+1 条线。自身积分反映这组氢的相对数量。
              </p>
              <ul className="space-y-1 text-slate-400 list-disc list-inside">
                <li>单峰 (s)：未分辨出裂分，小 J 或快速交换也可能导致单峰</li>
                <li>二重峰 (d, 1:1)：n = 1</li>
                <li>三重峰 (t, 1:2:1)：n = 2</li>
                <li>四重峰 (q, 1:3:3:1)：n = 3</li>
                <li>七重峰 (sept)：n = 6（典型异丙基 -CH(CH3)2）</li>
              </ul>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-2">
              <h4 className="font-semibold text-emerald-300">三、常见结构片段的典型峰形</h4>
              <p className="text-slate-300">仅凭相近的 J 值不能确定偶合伙伴，还要核对积分、裂分和结构。</p>
              <ul className="space-y-1.5 text-slate-300">
                <li><span className="font-mono text-cyan-300">-CH2CH3</span>：2H 四重峰 (q) + 3H 三重峰 (t)，且 J 值相等 (~7 Hz)</li>
                <li><span className="font-mono text-cyan-300">-CH(CH3)2</span>：1H 七重峰 (sept) + 6H 二重峰 (d)，J 值相等 (~6.8 Hz)</li>
                <li><span className="font-mono text-cyan-300">-C(CH3)3</span>：9H 单峰 (s)</li>
                <li><span className="font-mono text-cyan-300">para-C6H4-</span>：不同取代基时常见两组 2H 表观二重峰 (J ≈ 8–9 Hz)</li>
                <li><span className="font-mono text-cyan-300">-OH / -NH</span>：常呈宽单峰 (br s)，加 D₂O 振摇后可消失</li>
              </ul>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
