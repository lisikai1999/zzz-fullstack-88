<template>
  <div class="pipeline-canvas-wrapper">
    <div class="canvas-hint">Drag from the right edge of a node to another node to connect them</div>
    <div
      ref="containerRef"
      class="pipeline-canvas"
      @dragover.prevent
      @drop="onDrop"
    ></div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, nextTick, onUnmounted } from 'vue'
import cytoscape from 'cytoscape'
import edgehandles from 'cytoscape-edgehandles'
import dagre from 'cytoscape-dagre'

cytoscape.use(dagre)
cytoscape.use(edgehandles)

const props = defineProps({
  nodes: { type: Array, default: () => [] },
  edges: { type: Array, default: () => [] },
})

const emit = defineEmits(['node-added', 'edge-added', 'node-selected', 'node-moved', 'drop'])
const containerRef = ref(null)
let cy = null
let eh = null

watch(() => [props.nodes, props.edges], () => {
  buildGraph()
}, { deep: true })

function initCytoscape() {
  if (!containerRef.value) return

  cy = cytoscape({
    container: containerRef.value,
    style: [
      {
        selector: 'node',
        style: {
          'background-color': '#409eff',
          'label': 'data(label)',
          'color': '#fff',
          'text-valign': 'center',
          'text-halign': 'center',
          'font-size': '12px',
          'font-weight': 'bold',
          'width': 'label',
          'height': 36,
          'padding': '14px',
          'shape': 'roundrectangle',
          'text-wrap': 'wrap',
          'text-max-width': '120px',
        }
      },
      {
        selector: 'edge',
        style: {
          'width': 2,
          'line-color': '#909399',
          'target-arrow-color': '#909399',
          'target-arrow-shape': 'triangle',
          'curve-style': 'bezier',
          'arrow-scale': 1,
        }
      },
      // Edgehandles: the grab handle overlaps the node's right side
      {
        selector: '.eh-handle',
        style: {
          'background-color': '#f56c6c',
          'width': 14,
          'height': 14,
          'shape': 'ellipse',
          'overlay-opacity': 0,
          'border-width': 2,
          'border-color': '#fff',
        }
      },
      {
        selector: '.eh-hover',
        style: { 'background-color': '#e6a23c' }
      },
      {
        selector: '.eh-source',
        style: {
          'border-width': 3,
          'border-color': '#f56c6c',
        }
      },
      {
        selector: '.eh-target',
        style: {
          'border-width': 3,
          'border-color': '#67c23a',
          'background-color': '#67c23a',
        }
      },
      {
        selector: '.eh-preview, .eh-ghost-edge',
        style: {
          'line-color': '#f56c6c',
          'line-style': 'dashed',
          'target-arrow-color': '#f56c6c',
          'target-arrow-shape': 'triangle',
        }
      },
      {
        selector: ':selected',
        style: {
          'border-width': 3,
          'border-color': '#e6a23c',
        }
      },
      {
        selector: 'node.running',
        style: { 'background-color': '#409eff' }
      },
      {
        selector: 'node.success',
        style: { 'background-color': '#67c23a' }
      },
      {
        selector: 'node.failed',
        style: { 'background-color': '#f56c6c' }
      },
      {
        selector: 'node.pending',
        style: { 'background-color': '#909399' }
      },
      {
        selector: 'node.skipped',
        style: { 'background-color': '#e6a23c' }
      },
    ],
    layout: { name: 'preset' },
    elements: [],
    userZoomingEnabled: true,
    userPanningEnabled: true,
    boxSelectionEnabled: false,
  })

  // Edgehandles: handle appears on hover at node's right edge.
  // User drags from the handle to another node to create a connection.
  eh = cy.edgehandles({
    snap: true,
    noEdgeEventsInDraw: false,
    disableBrowserGestures: true,
    handlePosition: (node) => 'right right',
    handleInDrawMode: false,
    edgeType: () => 'flat',
    loopAllowed: () => false,
    nodeLoopOffset: -50,
    complete: (sourceNode, targetNode, addedEdge) => {
      addedEdge.remove()
      emit('edge-added', {
        source_key: sourceNode.id(),
        target_key: targetNode.id(),
        trigger_type: 'on_success',
      })
    },
  })

  // Do NOT enableDrawMode — handle only appears on hover,
  // feels like dragging directly from the node's right side.
}

function buildGraph() {
  if (!cy) return

  const elements = []
  props.nodes.forEach(n => {
    elements.push({
      group: 'nodes',
      data: { id: n.node_key, label: n.label, ...n },
      position: { x: n.position_x || 0, y: n.position_y || 0 },
      grabbable: true,
    })
  })
  props.edges.forEach(e => {
    const srcKey = e.source_key || e.source_node_key
    const tgtKey = e.target_key || e.target_node_key
    elements.push({
      group: 'edges',
      data: { id: `${srcKey}-${tgtKey}`, source: srcKey, target: tgtKey }
    })
  })

  cy.elements().remove()
  cy.add(elements)

  const hasPositions = props.nodes.some(n => n.position_x !== 0 || n.position_y !== 0)
  if (!hasPositions && elements.length > 0) {
    cy.layout({ name: 'dagre', rankDir: 'LR', nodeSep: 60, rankSep: 100, animate: true }).run()
  }

  cy.off('tap', 'node')
  cy.on('tap', 'node', (evt) => {
    emit('node-selected', evt.target.data())
  })

  cy.off('free', 'node')
  cy.on('free', 'node', (evt) => {
    const pos = evt.target.position()
    emit('node-moved', evt.target.id(), pos.x, pos.y)
  })
}

function onDrop(event) {
  const nodeType = event.dataTransfer.getData('node-type')
  if (!nodeType || !containerRef.value || !cy) return

  const rect = containerRef.value.getBoundingClientRect()
  const x = event.clientX - rect.left
  const y = event.clientY - rect.top

  const pan = cy.pan()
  const zoom = cy.zoom()
  const cyPos = { x: (x - pan.x) / zoom, y: (y - pan.y) / zoom }

  emit('drop', { x: cyPos.x, y: cyPos.y, nodeType })
}

onMounted(() => {
  nextTick(() => {
    initCytoscape()
    buildGraph()
  })
})

onUnmounted(() => {
  if (eh) { eh.destroy() }
  if (cy) { cy.destroy() }
})
</script>

<style scoped>
.pipeline-canvas-wrapper {
  flex: 1;
  display: flex;
  flex-direction: column;
  position: relative;
}
.canvas-hint {
  position: absolute;
  top: 8px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 12px;
  color: #909399;
  background: rgba(255,255,255,0.9);
  padding: 4px 12px;
  border-radius: 4px;
  z-index: 10;
  pointer-events: none;
}
.pipeline-canvas {
  flex: 1;
  min-height: 500px;
  background: #fafafa;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
}
</style>
