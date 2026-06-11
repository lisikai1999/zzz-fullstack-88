<template>
  <div ref="containerRef" class="lineage-graph"></div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted, nextTick } from 'vue'
import cytoscape from 'cytoscape'
import dagre from 'cytoscape-dagre'

cytoscape.use(dagre)

const props = defineProps({
  tables: { type: Array, default: () => [] },
  tableEdges: { type: Array, default: () => [] },
  columns: { type: Array, default: () => [] },
  columnEdges: { type: Array, default: () => [] },
  viewMode: { type: String, default: 'table' },
  highlightedNodes: { type: Object, default: () => new Set() },
  highlightedEdges: { type: Object, default: () => new Set() },
})

const emit = defineEmits(['node-selected'])
const containerRef = ref(null)
let cy = null

const graphStyle = [
  {
    selector: 'node',
    style: {
      'background-color': '#409eff',
      'label': 'data(label)',
      'color': '#303133',
      'text-valign': 'center',
      'text-halign': 'center',
      'font-size': '12px',
      'width': 'label',
      'height': 30,
      'padding': '10px',
      'shape': 'roundrectangle',
      'text-wrap': 'wrap',
      'text-max-width': '120px',
    }
  },
  {
    selector: 'node.column-node',
    style: {
      'background-color': '#67c23a',
      'font-size': '10px',
      'height': 24,
      'padding': '6px',
    }
  },
  {
    selector: 'edge',
    style: {
      'width': 2,
      'line-color': '#dcdfe6',
      'target-arrow-color': '#dcdfe6',
      'target-arrow-shape': 'triangle',
      'curve-style': 'bezier',
      'arrow-scale': 0.8,
    }
  },
  {
    selector: '.highlighted',
    style: {
      'background-color': '#f56c6c',
      'border-width': 2,
      'border-color': '#f56c6c',
    }
  },
  {
    selector: 'edge.highlighted',
    style: {
      'line-color': '#f56c6c',
      'target-arrow-color': '#f56c6c',
      'width': 3,
    }
  },
  {
    selector: '.dimmed',
    style: {
      'opacity': 0.25,
    }
  },
  {
    selector: ':selected',
    style: {
      'background-color': '#e6a23c',
      'border-width': 2,
      'border-color': '#e6a23c',
    }
  },
]

function initGraph() {
  if (!containerRef.value) return
  cy = cytoscape({
    container: containerRef.value,
    style: graphStyle,
    layout: { name: 'preset' },
    elements: [],
    userZoomingEnabled: true,
    userPanningEnabled: true,
  })
  cy.on('tap', 'node', (evt) => {
    const data = evt.target.data()
    const id = parseInt(data.id?.replace('table-', '').replace('col-', ''))
    emit('node-selected', { id, ...data })
  })
}

watch(() => [props.tables, props.tableEdges, props.columns, props.columnEdges, props.viewMode], () => {
  buildGraph()
}, { deep: true })

watch(() => [props.highlightedNodes, props.highlightedEdges], () => {
  applyHighlight()
}, { deep: true })

function buildGraph() {
  if (!cy) return
  const elements = []

  if (props.viewMode === 'table') {
    props.tables.forEach(t => {
      elements.push({
        group: 'nodes',
        data: { id: `table-${t.id}`, label: t.table_name, ...t },
        classes: 'table-node',
      })
    })
    props.tableEdges.forEach(e => {
      elements.push({
        group: 'edges',
        data: {
          id: `edge-${e.id}`,
          source: `table-${e.source_table_id}`,
          target: `table-${e.target_table_id}`,
        }
      })
    })
  } else {
    props.tables.forEach(t => {
      elements.push({
        group: 'nodes',
        data: { id: `table-${t.id}`, label: t.table_name, ...t },
        classes: 'table-node',
      })
    })
    props.columns.forEach(c => {
      elements.push({
        group: 'nodes',
        data: { id: `col-${c.id}`, label: c.column_name, parent: `table-${c.table_id}`, ...c },
        classes: 'column-node',
      })
    })
    props.columnEdges.forEach(e => {
      elements.push({
        group: 'edges',
        data: {
          id: `coledge-${e.id}`,
          source: `col-${e.source_column_id}`,
          target: `col-${e.target_column_id}`,
        }
      })
    })
  }

  cy.elements().remove()
  cy.add(elements)
  if (elements.length > 0) {
    cy.layout({ name: 'dagre', rankDir: 'LR', nodeSep: 50, rankSep: 100, animate: true, animationDuration: 300 }).run()
  }

  nextTick(applyHighlight)
}

function applyHighlight() {
  if (!cy) return
  cy.elements().removeClass('highlighted dimmed')

  const hasHighlight = props.highlightedNodes.size > 0 || props.highlightedEdges.size > 0
  if (!hasHighlight) return

  // Dim everything first
  cy.elements().addClass('dimmed')

  // Highlight selected nodes
  props.highlightedNodes.forEach(id => {
    const ele = cy.getElementById(id)
    if (ele.length) {
      ele.removeClass('dimmed')
      ele.addClass('highlighted')
    }
  })

  // Highlight selected edges
  props.highlightedEdges.forEach(id => {
    const ele = cy.getElementById(id)
    if (ele.length) {
      ele.removeClass('dimmed')
      ele.addClass('highlighted')
    }
  })
}

onMounted(() => {
  nextTick(() => {
    initGraph()
    buildGraph()
  })
})

onUnmounted(() => {
  if (cy) { cy.destroy(); cy = null }
})
</script>

<style scoped>
.lineage-graph {
  width: 100%;
  height: 100%;
  min-height: 500px;
  background: #fafafa;
  border-radius: 4px;
}
</style>
