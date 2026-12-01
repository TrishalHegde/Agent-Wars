// Phaser 3 integration starter: import this into your scene and adapt to your project.
export const ASSET_LAYERS = ["ground","terrain_decoration","ground_effects","structures","obstacles","bots","projectiles","combat_effects","ui_overlays"];
export function loadAgentWarsAssets(scene) {
  const bots=["assault","heavy","recon","guardian"];
  bots.forEach(n=>scene.load.image(`bot_${n}`,`assets/bots/${n}.png`));
  const tiles=["clean_industrial_metal","dark_metal","damaged_metal","sand","desert","cracked_concrete","ruined_concrete","burnt_terrain","toxic_terrain","energy_terrain","industrial_floor","battlefield_floor","metal_floor_variation"];
  tiles.forEach(n=>scene.load.image(`tile_${n}`,`assets/tiles/${n}.png`));
  scene.load.json("asset_manifest","assets/asset_manifest.json");
}
export function applyBotIdle(sprite,time=0) {
  sprite.setScale(1 + Math.sin(time/250)*0.015);
}
export function createBattlefieldLayers(scene) {
  const layers={};
  ASSET_LAYERS.forEach((name,i)=>layers[name]=scene.add.container(0,0).setDepth(i*100));
  return layers;
}
