package layout

import (
	"path"
	"strings"
)

type FeatureFirstResolver struct{ SrcRoot string }

func (r FeatureFirstResolver) Resolve(entity, layer, filename string) string {
	return path.Join(r.SrcRoot, entity, layer, filename)
}

func (r FeatureFirstResolver) ModulePath(entity, layer, dotted string) string {
	return strings.Join([]string{r.SrcRoot, entity, layer, dotted}, ".")
}
