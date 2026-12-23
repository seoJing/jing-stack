// Static shadcn/ui fragments from tools/ui. Only escaped text or trusted markup goes in a slot.
import ui from './shadcn.json' with { type: 'json' };

export { ui };
export const fill = (fragment, content) => fragment.replace('%%JING_CONTENT%%', () => content);
