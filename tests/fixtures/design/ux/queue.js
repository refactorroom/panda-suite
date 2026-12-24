exports.transition = (state, event) => {
  if (event === 'denied')
    return { ...state, phase: 'denied', message: 'Access unavailable' };
  if (event === 'confirm' && state.phase === 'idle')
    return { ...state, writes: state.writes + 1, phase: 'pending' };
  if (event === 'timeout' && state.phase === 'pending')
    return { ...state, phase: 'reconcile' };
  if (event === 'receipt' && ['pending', 'reconcile'].includes(state.phase))
    return { ...state, phase: 'done', focus: 'origin' };
  return state;
};
