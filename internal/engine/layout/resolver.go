package layout

import "fmt"

type PathResolver interface {
	Resolve(entity, layer, filename string) string
	ModulePath(entity, layer, dotted string) string
}

func For(name, srcRoot string) (PathResolver, error) {
	switch name {
	case "feature-first":
		return FeatureFirstResolver{SrcRoot: srcRoot}, nil
	case "layer-first":
		return LayerFirstResolver{SrcRoot: srcRoot}, nil
	default:
		return nil, fmt.Errorf("unknown layout %q", name)
	}
}
