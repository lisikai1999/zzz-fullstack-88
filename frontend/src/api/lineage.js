import api from './index'

export const parseSql = (sql, dialect = null) =>
  api.post('/lineage/parse', { sql, dialect })

export const getLineageGraph = (level = 'table') =>
  api.get('/lineage/graph', { params: { level } })

export const getTables = () =>
  api.get('/lineage/tables')

export const getTable = (tableId) =>
  api.get(`/lineage/tables/${tableId}`)

export const getUpstream = (tableId, depth = 3) =>
  api.get(`/lineage/tables/${tableId}/upstream`, { params: { depth } })

export const getDownstream = (tableId, depth = 3) =>
  api.get(`/lineage/tables/${tableId}/downstream`, { params: { depth } })

export const analyzeImpact = (params) =>
  api.post('/analysis/impact', params)

export const analyzeRootCause = (params) =>
  api.post('/analysis/root-cause', params)
