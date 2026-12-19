import { state, canControl, send, on, emit } from './core.js';

// Drag-to-reorder for the "Up next" list. The handle is a real button so it also works
// with the keyboard: focus it and press Arrow Up / Arrow Down.
export function initQueueReorder(list) {
    let drag = null;
    const trackIdAt = row => row.querySelector('.drag-handle')?.dataset.trackId || '';

    function clearStyles() {
        if (!drag) return;
        for (const row of drag.rows) { row.style.transform = ''; row.style.transition = ''; row.style.zIndex = ''; }
        drag.row.classList.remove('is-dragging'); list.classList.remove('is-reordering');
    }
    function finish(commit) {
        if (!drag) return;
        const { row, rows, from, to, id, handle, pointer } = drag;
        try { handle.releasePointerCapture(pointer); } catch { /* already released */ }
        clearStyles(); drag = null;
        if (!commit || from === to || !canControl()) return;
        // Show the new order immediately; the room state that follows confirms it.
        if (to > from) rows[to].after(row); else rows[to].before(row);
        send('move_up_next', { index: from, toIndex: to, trackId: id });
    }

    list.addEventListener('pointerdown', event => {
        const handle = event.target.closest?.('.drag-handle');
        if (!handle || !canControl() || (event.pointerType === 'mouse' && event.button !== 0)) return;
        const row = handle.closest('.track-row');
        const rows = [...list.children];
        const from = rows.indexOf(row);
        if (from < 0) return;
        event.preventDefault();
        handle.setPointerCapture(event.pointerId);
        const rects = rows.map(item => item.getBoundingClientRect());
        const step = rows.length > 1 ? Math.abs(rects[1].top - rects[0].top) : rects[0].height;
        drag = { handle, row, rows, from, to: from, startY: event.clientY, rects, step, id: handle.dataset.trackId, pointer: event.pointerId };
        row.classList.add('is-dragging'); list.classList.add('is-reordering');
        for (const item of rows) if (item !== row) item.style.transition = 'transform .16s cubic-bezier(.22,1,.36,1)';
        row.style.zIndex = '2';
        navigator.vibrate?.(8);
    });
    list.addEventListener('pointermove', event => {
        if (!drag || event.pointerId !== drag.pointer) return;
        const { rects, rows, from, row, step } = drag;
        const delta = event.clientY - drag.startY;
        row.style.transform = `translateY(${delta}px)`;
        const center = rects[from].top + rects[from].height / 2 + delta;
        let to = rects.findIndex(rect => center >= rect.top && center < rect.bottom);
        if (to < 0) to = center < rects[0].top ? 0 : rects.length - 1;
        if (to !== drag.to) navigator.vibrate?.(4);
        drag.to = to;
        rows.forEach((item, index) => {
            if (item === row) return;
            let shift = 0;
            if (from < to && index > from && index <= to) shift = -step;
            else if (from > to && index >= to && index < from) shift = step;
            item.style.transform = shift ? `translateY(${shift}px)` : '';
        });
    });
    list.addEventListener('pointerup', event => { if (drag && event.pointerId === drag.pointer) finish(true); });
    list.addEventListener('pointercancel', event => { if (drag && event.pointerId === drag.pointer) finish(false); });
    list.addEventListener('keydown', event => {
        const handle = event.target.closest?.('.drag-handle');
        if (!handle || !canControl() || (event.key !== 'ArrowUp' && event.key !== 'ArrowDown')) return;
        const rows = [...list.children], row = handle.closest('.track-row'), from = rows.indexOf(row);
        const to = from + (event.key === 'ArrowUp' ? -1 : 1);
        if (from < 0 || to < 0 || to >= rows.length) return;
        event.preventDefault();
        if (to > from) rows[to].after(row); else rows[to].before(row);
        handle.focus();
        send('move_up_next', { index: from, toIndex: to, trackId: trackIdAt(row) });
    });
    // If the server refuses a move (the queue changed meanwhile), put the list back in sync.
    on('request-error', error => { if (error?.type === 'move_up_next') emit('room'); });
}
