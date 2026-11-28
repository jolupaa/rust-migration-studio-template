// Public synthetic catalog, in display order.
const inventory = [
  {id: 11, name: 'Field notes', category: 'paper'},
  {id: 20, name: 'Málaga map', category: 'paper'},
  {id: 31, name: 'Oak stamp', category: 'wood'},
];

function search(category = '') {
  if (!['', 'paper', 'wood', 'metal'].includes(category)) {
    return {status: 400, body: {error: 'invalid_category'}};
  }
  return {status: 200, body: {items: inventory.filter(item => !category || item.category === category)}};
}
module.exports = {search};
