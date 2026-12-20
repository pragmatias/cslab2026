// Cube configuration of the cslab lab.
// SQL API (port 15432): one login per profile; the security context it returns is the one
// the access policies read. REST API: the security context is the JWT payload.
// region: sql_auth
const SQL_USERS = {
  cube_global:     { password: process.env.CUBE_SQL_GLOBAL_PASSWORD,     securityContext: { role: 'global' } },
  cube_manager_fr: { password: process.env.CUBE_SQL_MANAGER_FR_PASSWORD, securityContext: { role: 'manager_fr', country: 'FR' } },
};

const fs = require('fs');
const path = require('path');
// A version string that changes when a model file changes: Cube recompiles the model on the next
// request instead of at the next restart (used by the propagation test, demo 3.2).
// region: schema_version
const modelVersion = () => {
  const dir = '/cube/conf/model';
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(path.join(d, e.name)) : [`${path.join(d, e.name)}:${fs.statSync(path.join(d, e.name)).mtimeMs}`]);
  return walk(dir).sort().join('|');
};
// endregion: schema_version

module.exports = {
  schemaVersion: () => modelVersion(),
  // Called on each new SQL API connection: Cube compares the returned password with the one sent.
  checkSqlAuth: (req, user) => {
    const entry = SQL_USERS[user];
    if (!entry) throw new Error(`Unknown SQL API user: ${user}`);
    return { password: entry.password, securityContext: entry.securityContext };
  },
  // Groups matched by `access_policy` entries.
  contextToGroups: ({ securityContext }) => (securityContext.role ? [securityContext.role] : []),
};
// endregion: sql_auth
