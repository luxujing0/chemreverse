/** Save a short text (a recovery code, a teacher key) as a .txt file on this device. */
export function downloadText(filename: string, text: string): boolean {
  try {
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.rel = 'noopener';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 0);
    return true;
  } catch {
    return false;
  }
}

export function recoveryCodeText(name: string, code: string): string {
  return [
    '氢语者 ChemReverse · 学习档案恢复码',
    '',
    `档案：${name}`,
    `恢复码：${code}`,
    '',
    '换设备或清除浏览器数据后，打开右上角的档案菜单，选择「用恢复码登录」即可找回档案。',
    '请勿发给别人：拿到恢复码的人可以打开你的档案。',
    '如果丢失：加入了班级的同学可以请老师在教师端重新生成。',
    `保存时间：${new Date().toLocaleString('zh-CN')}`,
    '',
  ].join('\n');
}

export function teacherKeyText(className: string, joinCode: string, key: string): string {
  return [
    '氢语者 ChemReverse · 教师密钥',
    '',
    `班级：${className}`,
    `班级码（发给学生）：${joinCode}`,
    `教师密钥（自己保存，勿发给学生）：${key}`,
    '',
    '换设备时，在「教师端」用教师密钥打开班级。',
    `保存时间：${new Date().toLocaleString('zh-CN')}`,
    '',
  ].join('\n');
}
