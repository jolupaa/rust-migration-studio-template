// The test harness supplies an in-memory sessions adapter and a frozen clock.
module.exports = (router, sessions, clock) => {
  router.post('/login', async (req, res) => {
    if (!await sessions.valid(req.body)) return res.status(401).json({code: 'invalid_credentials'});
    res.json(await sessions.issue(req.body.user, clock() + 600));
  });
  router.post('/refresh', async (req, res) => {
    const next = await sessions.consumeOnceAndRotate(req.body.refresh);
    if (!next) return res.status(401).json({code: 'invalid_session'});
    res.json(next);
  });
  router.get('/admin', async (req, res) => {
    const user = await sessions.authenticate(req, clock());
    if (!user || user.expires <= clock()) return res.sendStatus(401);
    if (user.role !== 'admin') return res.sendStatus(403);
    res.sendStatus(204);
  });
};
