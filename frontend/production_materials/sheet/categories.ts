/** 자재 종류의 이름과 색. */
import { T } from '../lib/words';

const WORD: Record<string, string> = { BOARD: '판재', EDGE: '엣지', GLASS: '유리·거울', HARDWARE: '철물', ETC: '기타' };
const COLOR: Record<string, string> = { BOARD: 'k-mdf18', EDGE: 'k-add', GLASS: 'k-pb15', HARDWARE: 'k-mdf27', ETC: 'k-etc' };

export const CATEGORIES = ['BOARD', 'EDGE', 'GLASS', 'HARDWARE', 'ETC'];

export const categoryWord = (code: string): string => T(WORD[code] || '기타');
export const categoryColor = (code: string): string => COLOR[code] || 'k-etc';
