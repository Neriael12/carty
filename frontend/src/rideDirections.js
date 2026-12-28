export const directionLabels = {
  outbound: 'הלוך',
  return: 'חזור',
  both: 'הלוך וחזור',
}

export function getRequestDirections(ride) {
  const outbound =
    ['outbound', 'both'].includes(ride.direction) && ride.seats_outbound > 0
  const returning =
    ['return', 'both'].includes(ride.direction) && ride.seats_return > 0
  return [
    ...(outbound ? ['outbound'] : []),
    ...(returning ? ['return'] : []),
    ...(outbound && returning ? ['both'] : []),
  ]
}

export function getDefaultRequestDirection(ride) {
  const available = getRequestDirections(ride)
  return available.includes(ride.direction)
    ? ride.direction
    : available[0] || ''
}
