package layout

import (
	"path"
	"strings"
)

type LayerFirstResolver struct{ SrcRoot string }

func (r LayerFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, layer, entity, filename)
}

func (r LayerFirstResolver) ModulePath(entity, layer, dotted string) string {
	return strings.Join([]string{r.SrcRoot, layer, entity, dotted}, ".")
}
