// stream.after returns the retained events in increasing id order.
module.exports = (app, stream) => {
  app.get('/events', (req, res) => {
    res.set('content-type', 'text/event-stream');
    const send = ev => res.write('id: ' + ev.id + '\nevent: stock\ndata: ' + JSON.stringify({sku: ev.sku, count: ev.count}) + '\n\n');
    const subscription = stream.replayAndSubscribeAfter(Number(req.get('Last-Event-ID') || 0), send);
    req.on('close', () => subscription.close());
  });
};
